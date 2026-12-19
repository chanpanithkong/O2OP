"""M13 shared inventory: balances, receipts, counts and shrinkage with approval, and the ordered staff feed."""
from decimal import Decimal
from typing import Any, Dict, Literal, Optional
import uuid
from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.merchants import outlet_for
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, forbidden, not_found, unprocessable
from app.models.auth import User
from app.models.catalog import Listing, Product, Sku
from app.models.merchant import Outlet
from app.models.orders import WorkIssue
from app.models.stock import Balance, Movement, StockEvent, StockRequest
from app.schemas.common import ok
from app.services import clock, stock
from app.services.pricing import num
from app.services.tx import audit, check_version, lock, notify, once

router = APIRouter(prefix="/inventory", tags=["Inventory"])
FEED_LIMIT = 500


class MovementIn(BaseModel):
    outlet_id: uuid.UUID
    sku_id: uuid.UUID
    reason: Literal["RECEIPT", "COUNT", "SHRINKAGE"]
    quantity: Decimal = Field(..., ge=0, max_digits=14, decimal_places=6)  # received, counted on the shelf, or lost
    evidence: str = Field(..., min_length=3, max_length=500)


class DecisionIn(BaseModel):
    version: int
    approve: bool
    reason: str = Field(..., min_length=3, max_length=300)


class PolicyIn(BaseModel):
    low_at: Optional[Decimal] = Field(default=None, ge=0, max_digits=14, decimal_places=6)
    buffer: Optional[Decimal] = Field(default=None, ge=0, max_digits=14, decimal_places=6)
    blocked: Optional[Decimal] = Field(default=None, ge=0, max_digits=14, decimal_places=6)


def balance_view(b: Balance, s: Sku, p: Optional[Product] = None, suspended: bool = False) -> Dict[str, Any]:
    level = "OUT" if b.atp <= 0 else "LOW" if b.low_at > 0 and b.atp <= b.low_at else "OK"
    return {"id": str(b.id), "sku_id": str(s.id), "sku": s.code, "unit": s.unit, "attributes": s.attributes, "title_km": p.title_km if p else None, "title_en": p.title_en if p else None,
            "on_hand": num(b.on_hand), "held": num(b.held), "blocked": num(b.blocked), "buffer": num(b.buffer), "available": num(max(b.atp, Decimal(0))), "low_at": num(b.low_at),
            "level": level, "suspended": suspended, "seq": b.seq}


@router.get("")
async def list_balances(outlet_id: uuid.UUID, q: Optional[str] = Query(default=None, max_length=80), level: Optional[Literal["OUT", "LOW"]] = None,
                        user: CurrentUser = Depends(require_permission("inventory", "view")), db: AsyncSession = Depends(get_db)):
    o = await outlet_for(db, user, outlet_id, "inventory", "view")
    stmt = (
        select(Balance, Sku, Product, Listing.suspended).join(Sku, Sku.id == Balance.sku_id).join(Product, Product.id == Sku.product_id)
        .outerjoin(Listing, (Listing.outlet_id == Balance.outlet_id) & (Listing.sku_id == Balance.sku_id)).where(Balance.outlet_id == o.id).order_by(Sku.code)
    )
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Sku.code.ilike(like), Sku.barcode == q.strip(), Product.title_en.ilike(like), Product.title_km.ilike(like)))
    rows = [balance_view(b, s, p, bool(x)) for b, s, p, x in (await db.execute(stmt.limit(1000))).all()]
    return ok([r for r in rows if level is None or r["level"] == level])


@router.get("/sync")
async def sync(outlet_id: uuid.UUID, cursor: Optional[int] = Query(default=None, ge=0), user: CurrentUser = Depends(require_permission("inventory", "view")), db: AsyncSession = Depends(get_db)):
    """API-036. Ordered changes after `cursor`, or a full snapshot when the client is too far behind (FR-085)."""
    o = await outlet_for(db, user, outlet_id, "inventory", "view")
    events = []
    if cursor is not None and 0 <= o.stock_cursor - cursor <= FEED_LIMIT:
        events = (await db.execute(select(StockEvent).where(StockEvent.outlet_id == o.id, StockEvent.cursor > cursor, StockEvent.cursor <= o.stock_cursor).order_by(StockEvent.cursor))).scalars().all()
        if len(events) == o.stock_cursor - cursor:
            return ok({"snapshot_required": False, "cursor": o.stock_cursor, "changes": [{"cursor": e.cursor, "sku_id": str(e.sku_id), "seq": e.seq, "available": num(e.available), "visible": e.visible} for e in events]})
    rows = (await db.execute(select(Balance).where(Balance.outlet_id == o.id).order_by(Balance.sku_id))).scalars().all()
    return ok({"snapshot_required": True, "cursor": o.stock_cursor, "snapshot": [{"sku_id": str(b.sku_id), "seq": b.seq, "available": num(max(b.atp, Decimal(0))), "visible": b.atp > 0} for b in rows]})


@router.post("/movements", status_code=201)
async def record(payload: MovementIn, request: Request, idempotency_key: Optional[str] = Header(default=None),
                 user: CurrentUser = Depends(require_permission("inventory", "create")), db: AsyncSession = Depends(get_db)):
    """API-035. A delivery counts at once; a count or a loss waits for a second person (FR-088)."""
    o = await outlet_for(db, user, payload.outlet_id, "inventory", "create")
    s = (await db.execute(select(Sku).where(Sku.id == payload.sku_id, Sku.shop_id == o.shop_id))).scalar_one_or_none()
    if s is None:
        raise not_found("SKU")
    if s.tracking != "STOCK":
        raise unprocessable("NOT_TRACKED", "Only stocked items have a quantity", "ទំនិញនេះមិនតាមដានស្តុកទេ")
    if payload.quantity == 0 and payload.reason != "COUNT":
        raise unprocessable("INVALID_INPUT", "Enter a quantity above zero", "សូមបញ្ចូលចំនួនធំជាងសូន្យ")

    async def work() -> dict:
        b = await stock.ensure_balance(db, o.id, s.id)
        if payload.reason == "RECEIPT":
            b = await stock.adjust(db, o.id, s.id, payload.quantity, "RECEIPT", f"receipt:{uuid.uuid4()}", payload.evidence, actor=user.id)
            await audit(db, request, user, "RECEIPT", "Balance", b.id, o.shop_id, new={"sku": s.code, "quantity": payload.quantity}, reason=payload.evidence)
            return {"state": "POSTED", "balance": balance_view(b, s)}
        r = StockRequest(id=uuid.uuid4(), balance_id=b.id, outlet_id=o.id, kind=payload.reason, quantity=payload.quantity, evidence=payload.evidence, state="PENDING", requested_by=user.id, version=1)
        db.add(r)
        await db.flush()
        await notify(db, o.shop_id, o.id, ("FINANCE", "MERCHANT_OWNER"), f"Stock {payload.reason.lower()} to approve: {s.code}", payload.evidence, "/inventory", "INFO")
        await audit(db, request, user, "REQUEST", "StockRequest", r.id, o.shop_id, new={"sku": s.code, "kind": r.kind, "quantity": r.quantity}, reason=payload.evidence)
        return {"state": "PENDING", "request_id": str(r.id)}

    return ok(await once(db, user.ref, "stock", idempotency_key, payload.model_dump(mode="json"), work))


@router.get("/requests")
async def list_requests(outlet_id: uuid.UUID, user: CurrentUser = Depends(require_permission("inventory", "view")), db: AsyncSession = Depends(get_db)):
    o = await outlet_for(db, user, outlet_id, "inventory", "view")
    rows = await db.execute(
        select(StockRequest, Balance, Sku.code, User.full_name_en).join(Balance, Balance.id == StockRequest.balance_id).join(Sku, Sku.id == Balance.sku_id)
        .join(User, User.id == StockRequest.requested_by).where(StockRequest.outlet_id == o.id).order_by(StockRequest.created_at.desc()).limit(100)
    )
    return ok([{"id": str(r.id), "sku": code, "kind": r.kind, "quantity": num(r.quantity), "on_hand": num(b.on_hand), "evidence": r.evidence, "state": r.state, "requested_by": name,
                "mine": r.requested_by == user.id, "version": r.version, "created_at": r.created_at.isoformat()} for r, b, code, name in rows.all()])


@router.post("/requests/{request_id}/decision")
async def decide(request_id: uuid.UUID, payload: DecisionIn, request: Request, user: CurrentUser = Depends(require_permission("inventory", "approve")), db: AsyncSession = Depends(get_db)):
    base = (await db.execute(select(StockRequest.outlet_id).where(StockRequest.id == request_id))).scalar()
    if base is None:
        raise not_found("Request")
    o = await outlet_for(db, user, base, "inventory", "approve")
    r = await lock(db, StockRequest, request_id, "Request")
    if r.requested_by == user.id:
        raise forbidden("Someone else must approve your stock change")
    check_version(r, payload.version)
    if r.state != "PENDING":
        raise conflict("INVALID_STATUS_TRANSITION", "This request was already decided")
    r.state, r.decided_by, r.decided_at, r.version = ("APPROVED" if payload.approve else "REJECTED"), user.id, clock.now(), r.version + 1
    if payload.approve:
        sku_id = (await db.execute(select(Balance.sku_id).where(Balance.id == r.balance_id))).scalar_one()
        b = (await stock.lock_balances(db, o.id, [sku_id]))[sku_id]
        if r.kind == "COUNT":
            # Goods that moved after the count are still right, so compare with the shelf as it was when counted.
            moved = (await db.execute(select(func.sum(Movement.delta)).where(Movement.balance_id == b.id, Movement.created_at > r.created_at))).scalar() or 0
            delta = r.quantity - (b.on_hand - Decimal(str(moved)))
        else:
            delta = -r.quantity
        if delta != 0:
            b = await stock.adjust(db, o.id, sku_id, delta, r.kind, f"request:{r.id}", r.evidence, actor=user.id)
        if b.on_hand < b.held:
            code = (await db.execute(select(Sku.code).where(Sku.id == sku_id))).scalar_one()
            short = num(b.held - b.on_hand)
            db.add(WorkIssue(outlet_id=o.id, kind="ALLOCATION", reason=f"{code}: {short} less than promised to open orders", details={"sku": code, "on_hand": num(b.on_hand), "held": num(b.held)}, state="OPEN", version=1))
            await notify(db, o.shop_id, o.id, ("MERCHANT_OWNER", "CASHIER"), f"Orders at risk: {code}", f"{short} units short", "/orders", "WARNING")
    await audit(db, request, user, "APPROVE" if payload.approve else "REJECT", "StockRequest", r.id, o.shop_id, new={"kind": r.kind, "quantity": r.quantity}, reason=payload.reason)
    await db.commit()
    return ok({"id": str(r.id), "state": r.state})


async def _balance(db: AsyncSession, user: CurrentUser, balance_id: uuid.UUID, action: str) -> tuple[Balance, Outlet]:
    b = (await db.execute(select(Balance).where(Balance.id == balance_id))).scalar_one_or_none()
    if b is None:
        raise not_found("Stock balance")
    return b, await outlet_for(db, user, b.outlet_id, "inventory", action)


@router.patch("/{balance_id}")
async def set_policy(balance_id: uuid.UUID, payload: PolicyIn, request: Request, user: CurrentUser = Depends(require_permission("inventory", "update")), db: AsyncSession = Depends(get_db)):
    """Low-stock level, safety buffer and blocked units (FR-077, FR-081)."""
    base, o = await _balance(db, user, balance_id, "update")
    balances = await stock.lock_balances(db, o.id, [base.sku_id])
    b = balances[base.sku_id]
    before, old = {b.sku_id: b.atp}, {"low_at": b.low_at, "buffer": b.buffer, "blocked": b.blocked}
    changes = payload.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(b, k, v)
    if b.atp != before[b.sku_id]:
        await stock.publish(db, o.id, before, balances)
    await audit(db, request, user, "UPDATE", "Balance", b.id, o.shop_id, old=old, new=changes)
    await db.commit()
    s = (await db.execute(select(Sku).where(Sku.id == b.sku_id))).scalar_one()
    return ok(balance_view(b, s))


@router.get("/{balance_id}/movements")
async def history(balance_id: uuid.UUID, user: CurrentUser = Depends(require_permission("inventory", "view")), db: AsyncSession = Depends(get_db)):
    await _balance(db, user, balance_id, "view")
    rows = (await db.execute(select(Movement).where(Movement.balance_id == balance_id).order_by(Movement.created_at.desc()).limit(100))).scalars().all()
    return ok([{"id": str(m.id), "delta": num(m.delta), "on_hand_after": num(m.on_hand_after), "reason": m.reason, "evidence": m.evidence, "at": m.created_at.isoformat()} for m in rows])
