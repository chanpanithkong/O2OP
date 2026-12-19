"""M12 counter sales and drawer shifts, with the shift-close part of M15."""
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional
import uuid
from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.merchants import outlet_for
from app.api.v1.payments import drawer_totals, open_shift, take_cash
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, forbidden, not_found, unprocessable
from app.models.auth import User
from app.models.merchant import Outlet
from app.models.money import Closing, Sale, Shift, Terminal
from app.schemas.common import ok
from app.services import clock, ordering, paying
from app.services.khqr import get_provider
from app.services.pricing import Item, price, public_lines, show, valid_amount
from app.services.tx import audit, check_version, lock, next_daily_number, notify, once, write_lock

router = APIRouter(tags=["POS and shifts"])


class SaleLine(BaseModel):
    sku_id: uuid.UUID
    qty: Decimal = Field(..., gt=0, le=999, max_digits=9, decimal_places=3)
    options: List[str] = Field(default_factory=list, max_length=20)


class QuoteIn(BaseModel):
    outlet_id: uuid.UUID
    currency: Literal["KHR", "USD"] = "KHR"
    lines: List[SaleLine] = Field(..., min_length=1, max_length=100)
    discount: Decimal = Field(default=Decimal(0), ge=0, max_digits=16, decimal_places=2)


class SaleIn(BaseModel):
    shift_id: uuid.UUID
    lines: List[SaleLine] = Field(..., min_length=1, max_length=100)
    tender: Literal["CASH", "KHQR"]
    expected_total: Decimal
    received: Optional[Decimal] = Field(default=None, ge=0, max_digits=16, decimal_places=2)
    discount: Decimal = Field(default=Decimal(0), ge=0, max_digits=16, decimal_places=2)
    discount_reason: Optional[str] = Field(default=None, max_length=300)


class ShiftIn(BaseModel):
    terminal_id: uuid.UUID
    currency: Literal["KHR", "USD"] = "KHR"
    opening: Decimal = Field(..., ge=0, max_digits=16, decimal_places=2)


class CloseIn(BaseModel):
    version: int
    counted: Decimal = Field(..., ge=0, max_digits=16, decimal_places=2)


class ApproveIn(BaseModel):
    version: int
    explanation: Optional[str] = Field(default=None, max_length=500)


# ------------------------------------------------------------------------------------------------ selling
async def _priced(db: AsyncSession, outlet: Outlet, lines: List[SaleLine], currency: str, discount: Decimal) -> Dict[str, Any]:
    valid_amount(discount, currency, "Discount")
    for x in lines:
        x.options.sort()
    return await price(db, outlet, [Item(x.sku_id, x.qty, x.options, str(n)) for n, x in enumerate(lines)], currency, clock.now(), discount)


@router.post("/pos/quote")
async def quote_sale(payload: QuoteIn, user: CurrentUser = Depends(require_permission("pos", "view")), db: AsyncSession = Depends(get_db)):
    """Totals for the screen. Nothing is reserved or saved."""
    o = await outlet_for(db, user, payload.outlet_id, "pos", "view")
    return ok(public_lines(await _priced(db, o, payload.lines, payload.currency, payload.discount)))


@router.post("/pos/sales", status_code=201)
async def sell(payload: SaleIn, request: Request, response: Response, idempotency_key: Optional[str] = Header(default=None),
               user: CurrentUser = Depends(require_permission("pos", "create")), db: AsyncSession = Depends(get_db)):
    """API-034. One commit for order, stock, money and drawer, on the same balances as online orders (FR-076)."""

    async def work() -> dict:
        s = (await db.execute(select(Shift).where(Shift.id == payload.shift_id))).scalar_one_or_none()
        if s is None:
            raise not_found("Shift")
        o = await outlet_for(db, user, s.outlet_id, "pos", "create")
        shift = await open_shift(db, user, s.id, o.id, s.currency)
        t = await lock(db, Terminal, shift.terminal_id, "Terminal")
        if t.revoked_at is not None:
            raise conflict("TERMINAL_REVOKED", "This terminal was removed from the branch", "ម៉ាស៊ីននេះត្រូវបានដកសិទ្ធិ")
        if payload.discount > 0:
            user.require(o.shop_id, o.id, "pos", "approve", "Outlet")  # only a holder of the override duty may change the price (FR-075)
            if not payload.discount_reason or len(payload.discount_reason.strip()) < 3:
                raise unprocessable("REASON_REQUIRED", "Give a reason for the discount", "សូមបញ្ជាក់មូលហេតុបញ្ចុះតម្លៃ")
        priced = await _priced(db, o, payload.lines, shift.currency, payload.discount)
        if priced["problems"]:
            raise conflict("STOCK_CHANGED", "Some items cannot be sold now", "ទំនិញមួយចំនួនមិនអាចលក់បាន", priced["problems"])
        if priced["total"] != payload.expected_total:
            raise conflict("PRICE_CHANGED", "The price changed. Check the new total.", "តម្លៃបានផ្លាស់ប្តូរ", {"total": show(priced["total"], shift.currency)})
        order = await ordering.create_order(db, o, priced, buyer_ref=f"pos:{shift.id}", source="POS", mode="COUNTER", tender=payload.tender)
        change = intent = None
        if payload.tender == "CASH":
            if payload.received is None:
                raise unprocessable("INSUFFICIENT_TENDER", "Enter the cash received", "សូមបញ្ចូលប្រាក់ទទួលបាន")
            change = await take_cash(db, shift, order, payload.received)
            await ordering.paid(db, order, user.ref)
        else:
            if order.total <= 0:
                raise unprocessable("INVALID_INPUT", "KHQR needs an amount above zero")
            intent = await paying.create_intent(db, order)
            intent.qr_payload, intent.status = get_provider(intent.provider).qr(intent), "PENDING"
            db.add(Sale(shift_id=shift.id, order_id=order.id, method="KHQR", total=order.total, status="PENDING_QR"))
            await db.flush()
        await audit(db, request, user, "SALE", "Order", order.id, o.shop_id, new={"total": order.total, "tender": payload.tender, "discount": payload.discount}, reason=payload.discount_reason)
        return {"order_id": str(order.id), "order_no": order.public_no, "total": show(order.total, order.currency), "currency": order.currency, "pay_state": order.pay_state,
                "fulfillment": order.fulfillment, "change": show(change, order.currency) if change is not None else None, "intent_id": str(intent.id) if intent else None}

    result = await once(db, user.ref, "pos-sale", idempotency_key, payload.model_dump(mode="json"), work)
    if result["replay"]:
        response.status_code = 200
    return ok(result)


# ------------------------------------------------------------------------------------------------ shifts
async def shift_view(db: AsyncSession, s: Shift, user: CurrentUser, shop_id: uuid.UUID) -> Dict[str, Any]:
    c = s.currency
    name = (await db.execute(select(User.full_name_en).where(User.id == s.cashier_id))).scalar()
    d = {"id": str(s.id), "number": s.number, "terminal_id": str(s.terminal_id), "outlet_id": str(s.outlet_id), "cashier": name, "mine": s.cashier_id == user.id, "currency": c,
         "opening": show(s.opening, c), "opened_at": s.opened_at.isoformat(), "closed_at": s.closed_at.isoformat() if s.closed_at else None, "state": s.state, "version": s.version,
         "counted": show(s.counted, c) if s.counted is not None else None, "expected": None, "closing": None}
    closing = (await db.execute(select(Closing).where(Closing.shift_id == s.id))).scalar_one_or_none()
    # The count is blind: whoever counts an open drawer is not told what it should hold (FR-108).
    if s.state == "OPEN" and s.cashier_id != user.id and user.allowed(shop_id, s.outlet_id, "shifts", "approve"):
        d["expected"] = show((await drawer_totals(db, s))["EXPECTED"], c)
    if closing:
        d["expected"] = show(closing.expected, c)
        d["closing"] = {"id": str(closing.id), "statement": closing.statement, "expected": show(closing.expected, c), "counted": show(closing.counted, c), "variance": show(closing.variance, c),
                        "approved": closing.approved_by is not None, "explanation": closing.explanation, "version": closing.version}
    return d


@router.get("/shifts")
async def list_shifts(outlet_id: uuid.UUID, user: CurrentUser = Depends(require_permission("shifts", "view")), db: AsyncSession = Depends(get_db)):
    o = await outlet_for(db, user, outlet_id, "shifts", "view")
    stmt = select(Shift).where(Shift.outlet_id == o.id)
    if not user.allowed(o.shop_id, o.id, "shifts", "approve"):
        stmt = stmt.where(Shift.cashier_id == user.id)
    rows = (await db.execute(stmt.order_by(Shift.opened_at.desc()).limit(60))).scalars().all()
    return ok([await shift_view(db, s, user, o.shop_id) for s in rows])


@router.post("/shifts", status_code=201)
async def start_shift(payload: ShiftIn, request: Request, user: CurrentUser = Depends(require_permission("shifts", "create")), db: AsyncSession = Depends(get_db)):
    """API-033. One open drawer per terminal and currency (FR-074)."""
    valid_amount(payload.opening, payload.currency, "Opening float")
    await write_lock(db)
    t = await lock(db, Terminal, payload.terminal_id, "Terminal")
    o = await outlet_for(db, user, t.outlet_id, "shifts", "create")
    if t.revoked_at is not None:
        raise conflict("TERMINAL_REVOKED", "This terminal was removed from the branch", "ម៉ាស៊ីននេះត្រូវបានដកសិទ្ធិ")
    number = await next_daily_number(db, f"S-{o.id.hex[:18]}", f"{o.code}-SH", o.timezone, 3)
    s = Shift(id=uuid.uuid4(), terminal_id=t.id, outlet_id=o.id, cashier_id=user.id, number=number, currency=payload.currency, opening=payload.opening, opened_at=clock.now(), last_seq=0, state="OPEN", version=1)
    db.add(s)
    try:
        await db.flush()
    except IntegrityError:
        raise conflict("SHIFT_OPEN", "This terminal already has an open drawer in that currency", "ម៉ាស៊ីននេះមានវេនកំពុងបើករួចហើយ")
    await audit(db, request, user, "OPEN", "Shift", s.id, o.shop_id, new={"opening": payload.opening, "currency": payload.currency})
    await db.commit()
    return ok(await shift_view(db, s, user, o.shop_id))


@router.post("/shifts/{shift_id}/close")
async def close_shift(shift_id: uuid.UUID, payload: CloseIn, request: Request, user: CurrentUser = Depends(require_permission("shifts", "process")), db: AsyncSession = Depends(get_db)):
    """API-046. Freezes the ledger at its last entry and compares it with the count (FR-108)."""
    base = (await db.execute(select(Shift).where(Shift.id == shift_id))).scalar_one_or_none()
    if base is None:
        raise not_found("Shift")
    o = await outlet_for(db, user, base.outlet_id, "shifts", "process")
    s = await lock(db, Shift, shift_id, "Shift")
    if s.cashier_id != user.id and not user.allowed(o.shop_id, o.id, "shifts", "approve"):
        raise forbidden("Only the cashier of this shift can count it")
    if s.state != "OPEN":
        raise conflict("SHIFT_CLOSED", "This drawer shift is closed", "វេននេះបានបិទហើយ")
    check_version(s, payload.version)
    valid_amount(payload.counted, s.currency, "Counted cash")
    if (await db.execute(select(Sale.id).where(Sale.shift_id == s.id, Sale.status == "PENDING_QR").limit(1))).first():
        raise conflict("TENDER_UNRESOLVED", "A KHQR sale in this shift is still being checked", "មានការលក់ KHQR កំពុងផ្ទៀងផ្ទាត់")
    t = await drawer_totals(db, s)
    sales = dict((await db.execute(select(Sale.method, func.sum(Sale.total)).where(Sale.shift_id == s.id, Sale.status == "COMMITTED").group_by(Sale.method))).all())
    count = (await db.execute(select(func.count(Sale.id)).where(Sale.shift_id == s.id, Sale.status == "COMMITTED"))).scalar() or 0
    c, variance = s.currency, payload.counted - t["EXPECTED"]
    s.state, s.counted, s.closed_at, s.version = "COUNTED", payload.counted, clock.now(), s.version + 1
    statement = {"number": s.number, "currency": c, "opening": show(s.opening, c), "cash_in": show(t["TENDER"], c), "change_out": show(t["CHANGE"], c), "refunds_out": show(t["REFUND"], c),
                 "cash_sales": show(Decimal(str(sales.get("CASH") or 0)), c), "khqr_sales": show(Decimal(str(sales.get("KHQR") or 0)), c), "sales": count,
                 "opened_at": s.opened_at.isoformat(), "closed_at": s.closed_at.isoformat()}
    closing = Closing(id=uuid.uuid4(), shift_id=s.id, cutoff_seq=s.last_seq, statement=statement, expected=t["EXPECTED"], counted=payload.counted, variance=variance, counted_by=user.id, version=1)
    db.add(closing)
    await db.flush()
    await notify(db, o.shop_id, o.id, ("FINANCE", "MERCHANT_OWNER"), f"Shift to approve: {s.number}", f"Difference {show(variance, c)} {c}", "/shifts", "WARNING" if variance else "INFO")
    await audit(db, request, user, "COUNT", "Shift", s.id, o.shop_id, new={"counted": payload.counted, "expected": t["EXPECTED"], "variance": variance})
    await db.commit()
    return ok(await shift_view(db, s, user, o.shop_id))


@router.post("/closings/{closing_id}/approve")
async def approve_closing(closing_id: uuid.UUID, payload: ApproveIn, request: Request, user: CurrentUser = Depends(require_permission("shifts", "approve")), db: AsyncSession = Depends(get_db)):
    """API-047. Someone who did not count the drawer signs it off; a difference needs an explanation."""
    sid = (await db.execute(select(Closing.shift_id).where(Closing.id == closing_id))).scalar()
    if sid is None:
        raise not_found("Closing")
    s = await lock(db, Shift, sid, "Shift")
    o = await outlet_for(db, user, s.outlet_id, "shifts", "approve")
    c = await lock(db, Closing, closing_id, "Closing")
    if user.id in (c.counted_by, s.cashier_id):
        raise forbidden("Someone else must approve a drawer you counted")
    check_version(c, payload.version)
    if c.approved_by is not None:
        raise conflict("INVALID_STATUS_TRANSITION", "This shift is already approved")
    if c.variance != 0 and (not payload.explanation or len(payload.explanation.strip()) < 3):
        raise unprocessable("REASON_REQUIRED", "Explain the cash difference", "សូមពន្យល់ពីភាពខុសគ្នានៃសាច់ប្រាក់")
    c.approved_by, c.explanation, c.version = user.id, payload.explanation, c.version + 1
    s.state, s.version = "CLOSED", s.version + 1
    await audit(db, request, user, "APPROVE", "Closing", c.id, o.shop_id, new={"variance": c.variance}, reason=payload.explanation)
    await db.commit()
    return ok(await shift_view(db, s, user, o.shop_id))
