"""M04 QR entry, M05 storefront and basket, M06 pickup/table quotes, M07 checkout."""
import asyncio
from datetime import timedelta
from decimal import Decimal
import json
from typing import Any, Dict, List, Literal, Optional
import uuid
from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import segno
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.buyer_auth import PHONE
from app.api.v1.merchants import new_qr_token, outlet_for, shop_for
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal, get_db
from app.core.deps import Buyer, CurrentUser, get_buyer, get_principal, require_permission
from app.core.exceptions import AppException, conflict, not_found, unprocessable
from app.models.catalog import Product, Sku
from app.models.merchant import DiningTable, Merchant, Outlet, QrLink, Shop, Visit
from app.models.orders import Order
from app.models.selling import Cart, CartLine, Checkout, OperationKey, Quote
from app.models.stock import StockEvent
from app.schemas.common import ok
from app.services import clock, ordering, paying, stock, vault
from app.services.pricing import Item, assert_taking_orders, blocked_reason, check_options, current_prices, num, open_now, price, public_lines, show
from app.services.tx import audit, lock, once, write_lock

router = APIRouter(tags=["Storefront"])


class QrIn(BaseModel):
    kind: Literal["SHOP", "TABLE"]
    table_id: Optional[uuid.UUID] = None


class RotateIn(BaseModel):
    reason: str = Field(..., min_length=3, max_length=300)


class CartIn(BaseModel):
    outlet_id: uuid.UUID
    visit_id: Optional[uuid.UUID] = None
    currency: Optional[Literal["KHR", "USD"]] = None


class LineIn(BaseModel):
    sku_id: uuid.UUID
    qty: Decimal = Field(..., ge=0, le=999, max_digits=9, decimal_places=3)  # 0 removes the line
    options: List[str] = Field(default_factory=list, max_length=20)


class QuoteIn(BaseModel):
    cart_id: uuid.UUID
    version: int
    mode: Literal["TABLE", "PICKUP", "DELIVERY"]


class CheckoutIn(BaseModel):
    quote_id: uuid.UUID
    tender: Literal["KHQR", "COUNTER"]
    accepted_total: Decimal  # what the buyer saw and agreed to
    table_id: Optional[uuid.UUID] = None
    contact_name: Optional[str] = Field(default=None, max_length=80)
    contact_phone: Optional[str] = Field(default=None, max_length=20)
    note: Optional[str] = Field(default=None, max_length=300)


# ------------------------------------------------------------------------------------------------ printed codes
def qr_view(q: QrLink, table: Optional[str], token: Optional[str]) -> Dict[str, Any]:
    return {"id": str(q.id), "outlet_id": str(q.outlet_id), "kind": q.kind, "table_id": str(q.table_id) if q.table_id else None, "table": table, "revision": q.revision,
            "revoked": q.revoked_at is not None, "url": f"{get_settings().PUBLIC_URL}/q/{token}" if token else None, "created_at": q.created_at.isoformat()}


@router.get("/outlets/{outlet_id}/qr-links")
async def list_qr(outlet_id: uuid.UUID, user: CurrentUser = Depends(require_permission("qr_codes", "view")), db: AsyncSession = Depends(get_db)):
    await outlet_for(db, user, outlet_id, "qr_codes", "view")
    rows = await db.execute(select(QrLink, DiningTable.label).outerjoin(DiningTable, DiningTable.id == QrLink.table_id).where(QrLink.outlet_id == outlet_id, QrLink.revoked_at.is_(None)).order_by(QrLink.kind, DiningTable.label))
    return ok([qr_view(q, label, vault.decrypt(q.token_cipher)) for q, label in rows.all()])


@router.post("/outlets/{outlet_id}/qr-links", status_code=201)
async def create_qr(outlet_id: uuid.UUID, payload: QrIn, request: Request, user: CurrentUser = Depends(require_permission("qr_codes", "create")), db: AsyncSession = Depends(get_db)):
    """API-012. One live code per shop front and per table (FR-025, FR-026)."""
    o = await outlet_for(db, user, outlet_id, "qr_codes", "create")
    table = None
    if payload.kind == "TABLE":
        table = (await db.execute(select(DiningTable).where(DiningTable.id == payload.table_id, DiningTable.outlet_id == o.id))).scalar_one_or_none()
        if table is None:
            raise not_found("Table")
    await write_lock(db)
    same = QrLink.table_id == table.id if table else QrLink.table_id.is_(None)
    old = (await db.execute(select(QrLink).where(QrLink.outlet_id == o.id, QrLink.kind == payload.kind, same, QrLink.revoked_at.is_(None)))).scalars().first()
    if old:
        return ok(qr_view(old, table.label if table else None, vault.decrypt(old.token_cipher)))
    raw, hashed, cipher = new_qr_token()
    q = QrLink(id=uuid.uuid4(), outlet_id=o.id, table_id=table.id if table else None, kind=payload.kind, token_hash=hashed, token_cipher=cipher, revision=1, created_by=user.id)
    db.add(q)
    await db.flush()
    await audit(db, request, user, "CREATE", "QrLink", q.id, o.shop_id, new={"kind": q.kind, "table": table.label if table else None})
    await db.commit()
    return ok(qr_view(q, table.label if table else None, raw))


@router.post("/qr-links/{qr_id}/rotate")
async def rotate_qr(qr_id: uuid.UUID, payload: RotateIn, request: Request, user: CurrentUser = Depends(require_permission("qr_codes", "update")), db: AsyncSession = Depends(get_db)):
    """API-013. The old print stops working; orders and other tables are untouched (FR-028, BR-04B)."""
    q = await lock(db, QrLink, qr_id, "QR code")
    o = await outlet_for(db, user, q.outlet_id, "qr_codes", "update")
    if q.revoked_at is not None:
        raise conflict("ALREADY_ROTATED", "This code was already replaced", "កូដនេះត្រូវបានប្តូររួចហើយ")
    q.revoked_at, q.revoke_reason = clock.now(), payload.reason
    raw, hashed, cipher = new_qr_token()
    fresh = QrLink(id=uuid.uuid4(), outlet_id=q.outlet_id, table_id=q.table_id, kind=q.kind, token_hash=hashed, token_cipher=cipher, revision=q.revision + 1, created_by=user.id)
    db.add(fresh)
    await audit(db, request, user, "ROTATE", "QrLink", q.id, o.shop_id, reason=payload.reason)
    await db.commit()
    label = (await db.execute(select(DiningTable.label).where(DiningTable.id == q.table_id))).scalar() if q.table_id else None
    return ok(qr_view(fresh, label, raw))


@router.get("/qr.svg")
async def qr_image(data: str = Query(..., min_length=1, max_length=600)):
    """Draws a code for text the caller already has. It stores and looks up nothing."""
    return Response(segno.make(data, error="m").svg_inline(scale=8, border=2), media_type="image/svg+xml", headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------------------------------------ public reads
async def public_shop(db: AsyncSession, slug: Optional[str] = None, shop_id: Optional[uuid.UUID] = None) -> Shop:
    """Only published shops of active merchants exist for the public (BR-02A)."""
    stmt = select(Shop).join(Merchant, Merchant.id == Shop.merchant_id).where(Shop.publication == "PUBLISHED", Merchant.application_state == "ACTIVE")
    shop = (await db.execute(stmt.where(Shop.slug == slug.lower() if slug else Shop.id == shop_id))).scalar_one_or_none()
    if shop is None:
        raise not_found("Shop")
    return shop


async def public_outlet(db: AsyncSession, outlet_id: uuid.UUID) -> Outlet:
    o = (await db.execute(select(Outlet).where(Outlet.id == outlet_id))).scalar_one_or_none()
    if o is None:
        raise not_found("Outlet")
    await public_shop(db, shop_id=o.shop_id)
    return o


async def outlet_public_view(db: AsyncSession, o: Outlet) -> Dict[str, Any]:
    r = await paying.active_receiver(db, o.id, o.currency)
    return {"id": str(o.id), "code": o.code, "name_km": o.name_km, "name_en": o.name_en, "address": o.address, "province": o.province, "khan": o.khan, "sangkat": o.sangkat,
            "phone": o.phone, "currency": o.currency, "hours": o.hours, "open": open_now(o, clock.now()) and not o.paused, "paused": o.paused,
            "modes": [m for m in o.modes if m != "DELIVERY"],  # delivery opens in the next release phase
            "tenders": (["KHQR"] if r else []) + (["COUNTER"] if o.counter_tender else []), "cursor": o.stock_cursor}


@router.get("/shops/{slug}/storefront")
async def storefront(slug: str, db: AsyncSession = Depends(get_db)):
    shop = await public_shop(db, slug)
    outlets = (await db.execute(select(Outlet).where(Outlet.shop_id == shop.id).order_by(Outlet.code))).scalars().all()
    return ok({"slug": shop.slug, "name_km": shop.name_km, "name_en": shop.name_en, "accent": (shop.theme or {}).get("accent"), "outlets": [await outlet_public_view(db, o) for o in outlets]})


@router.get("/entry/{token}")
async def enter(token: str, buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    """API-014. Resolves a printed code to its shop, branch and table. It can never start a payment (FR-029)."""
    q = (await db.execute(select(QrLink).where(QrLink.token_hash == vault.digest(token)))).scalar_one_or_none()
    if q is None:
        raise not_found("QR code")
    if q.revoked_at is not None:
        raise AppException(410, "RESCAN_REQUIRED", "This code was replaced. Please scan the new code at the shop.", "កូដនេះត្រូវបានប្តូរ។ សូមស្កេនកូដថ្មីនៅហាង។")
    o = await public_outlet(db, q.outlet_id)
    shop = await public_shop(db, shop_id=o.shop_id)
    table = (await db.execute(select(DiningTable).where(DiningTable.id == q.table_id))).scalar_one_or_none() if q.table_id else None
    visit = Visit(id=uuid.uuid4(), qr_id=q.id, outlet_id=o.id, table_id=q.table_id, channel=buyer.channel, owner_ref=buyer.ref, expires_at=clock.now() + timedelta(hours=6))
    db.add(visit)
    await db.commit()
    return ok({"visit_id": str(visit.id), "shop": {"slug": shop.slug, "name_km": shop.name_km, "name_en": shop.name_en}, "outlet": await outlet_public_view(db, o),
               "table": {"id": str(table.id), "label": table.label} if table else None})


async def catalog_page(db: AsyncSession, o: Outlet, category: Optional[str], q: Optional[str], offset: int, limit: int, preview: bool) -> Dict[str, Any]:
    now = clock.now()
    stmt = select(Product).options(selectinload(Product.skus), selectinload(Product.modifiers)).where(Product.shop_id == o.shop_id)
    if not preview:
        stmt = stmt.where(Product.visibility == "VISIBLE", Product.pharmacy_review.in_(("NONE", "APPROVED")))
    categories = sorted((await db.execute(select(Product.category).where(Product.shop_id == o.shop_id, Product.visibility == "VISIBLE").distinct())).scalars())
    if category:
        stmt = stmt.where(Product.category == category)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Product.title_en.ilike(like), Product.title_km.ilike(like), Product.synonyms.ilike(like), Product.id.in_(select(Sku.product_id).where(Sku.code.ilike(like)))))
    rows = (await db.execute(stmt.order_by(Product.category, Product.title_en, Product.id).offset(offset).limit(limit + 1))).scalars().all()
    more, rows = len(rows) > limit, rows[:limit]
    ids = [s.id for p in rows for s in p.skus]
    avail = await stock.availability(db, o.id, ids)
    prices = await current_prices(db, o.id, ids, o.currency, now)
    items = []
    for p in rows:
        skus = [
            {"id": str(s.id), "code": s.code, "attributes": s.attributes, "unit": s.unit, "price": show(prices[s.id].amount, o.currency), "price_version": prices[s.id].version,
             "left": num(avail[s.id].available) if avail[s.id].low and avail[s.id].available is not None else None}
            for s in p.skus if s.id in prices and avail[s.id].visible and (preview and s.active and s.sellable or blocked_reason(p, s, o, now) is None)
        ]
        if skus:
            items.append({
                "id": str(p.id), "title_km": p.title_km, "title_en": p.title_en, "description_km": p.description_km, "description_en": p.description_en, "category": p.category,
                "image_ref": p.image_ref, "skus": skus, "draft": p.visibility != "VISIBLE",
                "modifiers": [
                    {"group_code": m.group_code, "name_km": m.name_km, "name_en": m.name_en, "min_count": m.min_count, "max_count": m.max_count,
                     "choices": [{"code": c["code"], "name_km": c["name_km"], "name_en": c["name_en"], "price": (c.get("price") or {}).get(o.currency, "0")} for c in m.choices if c.get("active", True)]}
                    for m in p.modifiers
                ],
            })
    return {"items": items, "categories": categories, "currency": o.currency, "next_cursor": str(offset + limit) if more else None, "stock_cursor": o.stock_cursor}


async def _pick_outlet(db: AsyncSession, shop: Shop, code: str) -> Outlet:
    o = (await db.execute(select(Outlet).where(Outlet.shop_id == shop.id, Outlet.code == code.upper()))).scalar_one_or_none()
    if o is None:
        raise not_found("Outlet")
    return o


@router.get("/shops/{slug}/catalog")
async def public_catalog(slug: str, outlet: str, category: Optional[str] = None, q: Optional[str] = Query(default=None, max_length=80),
                         cursor: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100), db: AsyncSession = Depends(get_db)):
    """API-015. Only items that can be bought here right now; the same answer on every channel (FR-033, FR-082)."""
    return ok(await catalog_page(db, await _pick_outlet(db, await public_shop(db, slug), outlet), category, q, cursor, limit, preview=False))


@router.get("/shops/{shop_id}/preview")
async def preview_catalog(shop_id: uuid.UUID, outlet: str, user: CurrentUser = Depends(require_permission("catalog", "view")), db: AsyncSession = Depends(get_db)):
    """The owner's look at the customer page, drafts included, before anything is public (FR-032)."""
    shop = await shop_for(db, user, shop_id, "catalog", "view")
    return ok(await catalog_page(db, await _pick_outlet(db, shop, outlet), None, None, 0, 100, preview=True))


@router.get("/availability/stream")
async def availability_stream(request: Request, outlet_id: uuid.UUID, after: int = Query(0, ge=0), limit: int = Query(0, ge=0), db: AsyncSession = Depends(get_db)):
    """API-037. Server-sent stock hints: which items changed, never how many are on hand. `limit` ends the stream early."""
    await public_outlet(db, outlet_id)
    await db.close()

    async def feed():
        cursor, sent = after, 0
        while not await request.is_disconnected():
            async with AsyncSessionLocal() as s:
                rows = (await s.execute(select(StockEvent).where(StockEvent.outlet_id == outlet_id, StockEvent.cursor > cursor).order_by(StockEvent.cursor).limit(100))).scalars().all()
            if rows:
                cursor = rows[-1].cursor
                body = {"next": cursor, "changes": [{"sku_id": str(e.sku_id), "seq": e.cursor, "visible": e.visible} for e in rows]}
                yield f"id: {cursor}\ndata: {json.dumps(body)}\n\n"
                sent += 1
                if limit and sent >= limit:
                    return
            else:
                yield ": keep-alive\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(feed(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


# ------------------------------------------------------------------------------------------------ basket
async def cart_for(db: AsyncSession, buyer: Buyer, cart_id: uuid.UUID, locked: bool = False) -> Cart:
    if locked:
        await write_lock(db)
    stmt = select(Cart).options(selectinload(Cart.lines)).where(Cart.id == cart_id, Cart.owner_ref.in_(buyer.refs)).execution_options(populate_existing=True)
    cart = (await db.execute(stmt.with_for_update() if locked else stmt)).scalar_one_or_none()
    if cart is None:
        raise not_found("Cart")
    return cart


async def cart_view(db: AsyncSession, cart: Cart) -> Dict[str, Any]:
    o = await public_outlet(db, cart.outlet_id)
    priced = await price(db, o, [Item(x.sku_id, x.qty, x.options, str(x.id)) for x in cart.lines], cart.currency, clock.now())
    return {"id": str(cart.id), "outlet_id": str(cart.outlet_id), "visit_id": str(cart.visit_id) if cart.visit_id else None, "version": cart.version, "status": cart.status, **public_lines(priced)}


@router.post("/carts", status_code=201)
async def open_cart(payload: CartIn, buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    """API-018. One basket per branch; another shop gets its own and this one is kept (FR-036)."""
    o = await public_outlet(db, payload.outlet_id)
    await write_lock(db)
    if payload.visit_id:
        v = (await db.execute(select(Visit).where(Visit.id == payload.visit_id, Visit.owner_ref.in_(buyer.refs), Visit.outlet_id == o.id))).scalar_one_or_none()
        if v is None:
            raise not_found("Visit")
    cart = (
        await db.execute(select(Cart).options(selectinload(Cart.lines)).where(Cart.owner_ref.in_(buyer.refs), Cart.outlet_id == o.id, Cart.status == "ACTIVE", Cart.expires_at > clock.now()).order_by(Cart.created_at.desc()))
    ).scalars().first()
    if cart is None:
        cart = Cart(id=uuid.uuid4(), owner_ref=buyer.ref, outlet_id=o.id, currency=payload.currency or o.currency, status="ACTIVE", version=1,
                    expires_at=clock.now() + timedelta(seconds=get_settings().CART_TTL), lines=[])
        db.add(cart)
    if payload.visit_id and cart.visit_id != payload.visit_id:
        cart.visit_id, cart.version = payload.visit_id, cart.version + 1
    await db.commit()
    return ok(await cart_view(db, cart))


@router.get("/carts/{cart_id}")
async def get_cart(cart_id: uuid.UUID, buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    return ok(await cart_view(db, await cart_for(db, buyer, cart_id)))


@router.put("/carts/{cart_id}/lines/{line}")
async def put_line(cart_id: uuid.UUID, line: str, payload: LineIn, buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    """API-019. `line` is a line id, or "new". Stock is only looked at here, never reserved (FR-039)."""
    cart = await cart_for(db, buyer, cart_id, locked=True)
    if cart.status != "ACTIVE":
        raise conflict("CART_CLOSED", "This basket was already ordered", "កន្ត្រកនេះបានបញ្ជាទិញរួចហើយ")
    options = sorted(payload.options)
    row = next((x for x in cart.lines if str(x.id) == line), None)
    if row is None and line != "new":
        raise not_found("Basket line")
    if payload.qty == 0:
        if row is not None:
            cart.lines.remove(row)
    else:
        o = await public_outlet(db, cart.outlet_id)
        s = (await db.execute(select(Sku).options(selectinload(Sku.product).selectinload(Product.modifiers)).where(Sku.id == payload.sku_id, Sku.shop_id == o.shop_id))).scalar_one_or_none()
        if s is None or blocked_reason(s.product, s, o, clock.now()):
            raise not_found("Item")  # also hides restricted pharmacy items behind a direct id (FR-024)
        if s.unit not in ("G", "ML", "KG", "L") and payload.qty != int(payload.qty):
            raise unprocessable("INVALID_INPUT", "Order this item in whole units")
        check_options(s.product.modifiers, options, cart.currency)
        twin = next((x for x in cart.lines if x is not row and x.sku_id == s.id and x.options == options), None)
        if row is None and twin is not None:
            twin.qty += payload.qty
        elif row is None:
            cart.lines.append(CartLine(id=uuid.uuid4(), cart_id=cart.id, sku_id=s.id, qty=payload.qty, options=options, created_at=clock.now()))
        else:
            row.sku_id, row.qty, row.options = s.id, payload.qty, options
    cart.version += 1
    await db.commit()
    return ok(await cart_view(db, cart))


# ------------------------------------------------------------------------------------------------ quote and checkout
async def _context(db: AsyncSession, cart: Cart, mode: str, buyer: Buyer) -> tuple[Outlet, Optional[uuid.UUID]]:
    """Branch, mode and table, re-checked at quote time and again at checkout."""
    o = await public_outlet(db, cart.outlet_id)
    assert_taking_orders(o, clock.now())
    if mode == "DELIVERY" or mode not in o.modes:
        raise unprocessable("INVALID_MODE", "This branch does not offer that option yet", "សាខានេះមិនទាន់មានជម្រើសនេះ")
    if mode != "TABLE":
        return o, None
    v = (await db.execute(select(Visit).where(Visit.id == cart.visit_id, Visit.owner_ref.in_(buyer.refs)))).scalar_one_or_none() if cart.visit_id else None
    if v is None or v.table_id is None or v.expires_at <= clock.now():
        raise unprocessable("INVALID_MODE", "Scan the code on your table to order at the table", "សូមស្កេនកូដនៅលើតុរបស់អ្នក")
    if (await db.execute(select(QrLink.revoked_at).where(QrLink.id == v.qr_id))).scalar() is not None:
        raise AppException(410, "RESCAN_REQUIRED", "This code was replaced. Please scan the new code.", "សូមស្កេនកូដថ្មី")
    return o, v.table_id


@router.post("/quotes", status_code=201)
async def create_quote(payload: QuoteIn, buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    """API-021. A fixed price promise for 120 seconds. Pickup and table orders carry no delivery fee (FR-042)."""
    cart = await cart_for(db, buyer, payload.cart_id)
    if cart.version != payload.version:
        raise conflict("STALE_VERSION", "Your basket changed. Please review it again.", "កន្ត្រករបស់អ្នកបានផ្លាស់ប្តូរ", {"current": cart.version})
    if cart.status != "ACTIVE" or not cart.lines:
        raise conflict("CART_EMPTY", "Your basket is empty", "កន្ត្រករបស់អ្នកទទេ")
    o, table_id = await _context(db, cart, payload.mode, buyer)
    priced = await price(db, o, [Item(x.sku_id, x.qty, x.options, str(x.id)) for x in cart.lines], cart.currency, clock.now())
    if priced["problems"]:
        raise conflict("STOCK_CHANGED", "Some items are no longer available", "ទំនិញមួយចំនួនលែងមានហើយ", priced["problems"])
    q = Quote(id=uuid.uuid4(), cart_id=cart.id, cart_version=cart.version, mode=payload.mode, table_id=table_id, currency=cart.currency, snapshot=public_lines(priced),
              due=priced["total"], expires_at=clock.now() + timedelta(seconds=get_settings().QUOTE_TTL))
    db.add(q)
    await db.commit()
    table = (await db.execute(select(DiningTable.label).where(DiningTable.id == table_id))).scalar() if table_id else None
    return ok({"id": str(q.id), "mode": q.mode, "table_id": str(table_id) if table_id else None, "table": table, "outlet": o.code, "due": show(q.due, q.currency), "currency": q.currency,
               "delivery_fee": "0", "expires_at": q.expires_at.isoformat(), "tenders": (await outlet_public_view(db, o))["tenders"], "basket": q.snapshot})


@router.post("/checkout", status_code=201)
async def checkout(payload: CheckoutIn, response: Response, idempotency_key: Optional[str] = Header(default=None), buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    """API-022. Order, stock holds and payment attempt commit together or not at all (FR-047, FR-048)."""
    if payload.contact_phone and not PHONE.match(payload.contact_phone.replace(" ", "")):
        raise unprocessable("INVALID_PHONE", "Enter a Cambodian phone number, e.g. 012 345 678", "សូមបញ្ចូលលេខទូរសព្ទកម្ពុជា")

    async def work() -> dict:
        q = (await db.execute(select(Quote).where(Quote.id == payload.quote_id).with_for_update())).scalar_one_or_none()
        if q is None:
            raise not_found("Quote")
        cart = await cart_for(db, buyer, q.cart_id, locked=True)
        if cart.status != "ACTIVE" or (await db.execute(select(Checkout.id).where(Checkout.quote_id == q.id))).first():
            raise conflict("CART_CLOSED", "This basket was already ordered", "កន្ត្រកនេះបានបញ្ជាទិញរួចហើយ")
        if q.expires_at <= clock.now():
            raise conflict("QUOTE_EXPIRED", "The price check ran out. Please confirm again.", "សូមបញ្ជាក់តម្លៃម្តងទៀត")
        if cart.version != q.cart_version:
            raise conflict("STALE_VERSION", "Your basket changed. Please review it again.", "កន្ត្រករបស់អ្នកបានផ្លាស់ប្តូរ", {"current": cart.version})
        o, table_id = await _context(db, cart, q.mode, buyer)
        if q.mode == "TABLE" and not (payload.table_id == table_id == q.table_id):
            raise conflict("TABLE_MISMATCH", "The table does not match the code you scanned", "តុមិនត្រូវនឹងកូដដែលបានស្កេន")
        priced = await price(db, o, [Item(x.sku_id, x.qty, x.options, str(x.id)) for x in cart.lines], cart.currency, clock.now())
        if priced["problems"]:
            raise conflict("STOCK_CHANGED", "Some items are no longer available", "ទំនិញមួយចំនួនលែងមានហើយ", priced["problems"])
        if priced["total"] != q.due or payload.accepted_total != q.due:
            raise conflict("PRICE_CHANGED", "The price changed. Please review the new total.", "តម្លៃបានផ្លាស់ប្តូរ សូមពិនិត្យម្តងទៀត", {"total": show(priced["total"], cart.currency), "currency": cart.currency})
        if payload.tender == "COUNTER" and not o.counter_tender:
            raise conflict("TENDER_UNAVAILABLE", "This branch does not take payment at the counter", "សាខានេះមិនទទួលការបង់នៅបញ្ជរ")
        phone = payload.contact_phone or (vault.decrypt(buyer.identity.phone_cipher) if buyer.identity is not None and buyer.identity.phone_cipher else None)
        order = await ordering.create_order(db, o, priced, buyer_ref=buyer.ref, source=buyer.channel, mode=q.mode, tender=payload.tender, table_id=table_id,
                                            contact_name=payload.contact_name, contact_phone=phone, note=payload.note)
        db.add(Checkout(quote_id=q.id, order_id=order.id))
        cart.status = "COMMITTED"
        intent = await paying.create_intent(db, order) if payload.tender == "KHQR" else None
        return {"order_id": str(order.id), "order_no": order.public_no, "state": "awaiting_payment" if intent else "submitted", "amount": show(order.total, order.currency),
                "currency": order.currency, "intent_id": str(intent.id) if intent else None, "qr_deadline": intent.expires_at.isoformat() if intent else None,
                "hold_until": order.hold_until.isoformat()}

    result = await once(db, buyer.ref, "checkout", idempotency_key, payload.model_dump(mode="json"), work)
    if result["replay"]:
        response.status_code = 200
    return ok(result)


@router.get("/operations/{key}")
async def operation_result(key: str, who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    """API-023. After a lost response, ask here with the original key before trying again."""
    refs = who.refs if isinstance(who, Buyer) else [who.ref]
    row = (await db.execute(select(OperationKey).where(OperationKey.principal_ref.in_(refs), OperationKey.key_hash == vault.digest(key)))).scalars().first()
    if row is None:
        raise not_found("Operation")
    return ok({"state": "COMMITTED", "scope": row.scope, "result": row.result})


@router.get("/my/orders")
async def my_orders(buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    rows = await db.execute(select(Order, Outlet, Shop).join(Outlet, Outlet.id == Order.outlet_id).join(Shop, Shop.id == Order.shop_id).where(Order.buyer_ref.in_(buyer.refs)).order_by(Order.placed_at.desc()).limit(50))
    return ok([{"id": str(x.id), "order_no": x.public_no, "shop_slug": s.slug, "shop_km": s.name_km, "shop_en": s.name_en, "outlet": o.code, "total": show(x.total, x.currency),
                "currency": x.currency, "fulfillment": x.fulfillment, "pay_state": x.pay_state, "placed_at": x.placed_at.isoformat()} for x, o, s in rows.all()])
