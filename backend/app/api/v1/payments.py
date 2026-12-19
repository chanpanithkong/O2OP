"""M14 KHQR attempts and callbacks, M12 cash on orders, M15 refunds and payment cases."""
from decimal import Decimal
import json
import logging
from typing import Any, Dict, Literal, Optional
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, Header, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.orders import find_order, may_read
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal, get_db
from app.core.deps import Buyer, CurrentUser, get_principal, require_permission
from app.core.exceptions import AppException, bad_request, conflict, forbidden, not_found, unauthorized, unprocessable
from app.models.merchant import Outlet
from app.models.money import Callback, CashMove, Intent, Payment, PaymentCase, Refund, SandboxTransfer, Sale, Shift
from app.models.orders import Order
from app.schemas.common import ok
from app.services import clock, ordering, paying, vault
from app.services.khqr import Sandbox, callback_body, get_provider
from app.services.pricing import show, valid_amount
from app.services.tx import audit, check_version, lock, once

log = logging.getLogger("app.payments")
router = APIRouter(tags=["Payments"])


class CashIn(BaseModel):
    shift_id: uuid.UUID
    received: Decimal = Field(..., ge=0, max_digits=16, decimal_places=2)
    currency: Literal["KHR", "USD"]


class RefundIn(BaseModel):
    amount: Decimal = Field(..., gt=0, max_digits=16, decimal_places=2)
    reason: str = Field(..., min_length=3, max_length=300)


class DecisionIn(BaseModel):
    version: int
    approve: bool = True
    reason: str = Field(..., min_length=3, max_length=300)
    shift_id: Optional[uuid.UUID] = None  # the drawer that pays a cash refund


class CaseIn(BaseModel):
    version: int
    action: Literal["REFUND", "CLOSE"]
    reason: str = Field(..., min_length=3, max_length=500)


class SandboxIn(BaseModel):
    outcome: Literal["EXACT", "SHORT", "PENDING"] = "EXACT"
    callback: bool = True


# ------------------------------------------------------------------------------------------------ drawer ledger
async def open_shift(db: AsyncSession, user: CurrentUser, shift_id: uuid.UUID, outlet_id: uuid.UUID, currency: str, own: bool = True) -> Shift:
    s = await lock(db, Shift, shift_id, "Shift")
    if s.outlet_id != outlet_id:
        raise not_found("Shift")
    if s.state != "OPEN":
        raise conflict("SHIFT_CLOSED", "This drawer shift is closed", "វេននេះបានបិទហើយ")
    if own and s.cashier_id != user.id:
        raise forbidden("Use your own drawer shift")
    if s.currency != currency:
        raise conflict("CURRENCY_MISMATCH", f"This drawer holds {s.currency}", "រូបិយប័ណ្ណមិនត្រូវនឹងថតលុយ")
    return s


async def post_cash(db: AsyncSession, shift: Shift, kind: str, direction: str, amount: Decimal, source_ref: str, order_id: Optional[uuid.UUID]) -> None:
    if amount == 0:
        return
    shift.last_seq += 1
    db.add(CashMove(shift_id=shift.id, order_id=order_id, seq=shift.last_seq, direction=direction, amount=amount, kind=kind, source_ref=source_ref))
    await db.flush()


async def drawer_totals(db: AsyncSession, shift: Shift) -> Dict[str, Decimal]:
    rows = (await db.execute(select(CashMove.kind, func.sum(CashMove.amount)).where(CashMove.shift_id == shift.id).group_by(CashMove.kind))).all()
    t = {"TENDER": Decimal(0), "CHANGE": Decimal(0), "REFUND": Decimal(0), **{k: Decimal(str(v)) for k, v in rows}}
    t["EXPECTED"] = shift.opening + t["TENDER"] - t["CHANGE"] - t["REFUND"]
    return t


async def take_cash(db: AsyncSession, shift: Shift, order: Order, received: Decimal) -> Decimal:
    """Tender in, change out, one payment (FR-102). Returns the change."""
    valid_amount(received, order.currency, "Received cash")
    change = received - order.total
    if change < 0:
        raise unprocessable("INSUFFICIENT_TENDER", "The received cash is less than the total", "ប្រាក់ទទួលបានតិចជាងចំនួនសរុប")
    await post_cash(db, shift, "TENDER", "IN", received, f"tender:{order.id}", order.id)
    await post_cash(db, shift, "CHANGE", "OUT", change, f"change:{order.id}", order.id)
    if order.total > 0:
        db.add(Payment(order_id=order.id, method="CASH", provider_ref=f"shift:{shift.id}", transfer_ref=order.public_no, amount=order.total, currency=order.currency,
                       verified_at=clock.now(), status="APPLIED"))
    db.add(Sale(shift_id=shift.id, order_id=order.id, method="CASH", total=order.total, received=received, change=change, status="COMMITTED"))
    await db.flush()
    return change


@router.post("/orders/{order_id}/cash")
async def pay_cash(order_id: uuid.UUID, payload: CashIn, request: Request, idempotency_key: Optional[str] = Header(default=None),
                   user: CurrentUser = Depends(require_permission("pos", "process")), db: AsyncSession = Depends(get_db)):
    """API-042. Refused while a KHQR attempt could still succeed, so nobody pays twice (FR-101)."""
    await find_order(db, user, order_id, "pos", "process")

    async def work() -> dict:
        order = await ordering.lock_order(db, order_id)
        if await paying.live_intent(db, order.id) or order.pay_state == "AWAITING":
            raise conflict("TENDER_UNRESOLVED", "A KHQR payment is still being checked. Wait until it ends.", "កំពុងផ្ទៀងផ្ទាត់ KHQR សូមរង់ចាំ")
        if order.pay_state != "DUE_AT_COUNTER" or order.fulfillment in ("CANCELLED", "REJECTED", "EXPIRED"):
            raise conflict("NOT_PAYABLE", "Nothing is due on this order", "ការបញ្ជាទិញនេះមិនមានប្រាក់ត្រូវបង់ទេ")
        shift = await open_shift(db, user, payload.shift_id, order.outlet_id, payload.currency)
        if order.currency != payload.currency:
            raise conflict("CURRENCY_MISMATCH", f"This order is in {order.currency}")
        change = await take_cash(db, shift, order, payload.received)
        await ordering.paid(db, order, user.ref)
        await audit(db, request, user, "CASH", "Order", order.id, order.shop_id, new={"received": payload.received, "change": change, "shift": shift.number})
        return {"order_id": str(order.id), "applied": show(order.total, order.currency), "received": show(payload.received, order.currency), "change": show(change, order.currency), "pay_state": order.pay_state}

    return ok(await once(db, user.ref, "cash", idempotency_key, {"order": str(order_id), **payload.model_dump(mode="json")}, work))


# ------------------------------------------------------------------------------------------------ KHQR attempts
@router.post("/orders/{order_id}/khqr")
async def get_khqr(order_id: uuid.UUID, who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    """API-038. Returns the live attempt if there is one, with its original deadline (FR-090)."""
    await find_order(db, who, order_id, "payments", "create")
    order = await ordering.lock_order(db, order_id)
    intent = await paying.live_intent(db, order.id)
    if intent is None:
        if order.pay_state != "DUE_AT_COUNTER" or order.fulfillment in ("CANCELLED", "REJECTED", "EXPIRED") or order.total <= 0:
            raise conflict("NOT_PAYABLE", "Nothing is due on this order", "ការបញ្ជាទិញនេះមិនមានប្រាក់ត្រូវបង់ទេ")
        intent = await paying.create_intent(db, order)
        if order.hold_until is not None:
            order.hold_until = max(order.hold_until, intent.grace_until)
    if intent.qr_payload is None:
        intent.qr_payload, intent.status = get_provider(intent.provider).qr(intent), "PENDING"
    await db.commit()
    return ok(paying.intent_view(intent))


async def _intent(db: AsyncSession, who: CurrentUser | Buyer, intent_id: uuid.UUID, action: str) -> tuple[Intent, Order]:
    row = (await db.execute(select(Intent, Order).join(Order, Order.id == Intent.order_id).where(Intent.id == intent_id))).first()
    if row is None:
        raise not_found("Payment")
    may_read(who, row[1], "payments", action)
    return row[0], row[1]


@router.get("/payments/{intent_id}/status")
async def payment_status(intent_id: uuid.UUID, who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    """API-040. Only the stored, verified state. Coming back from a bank app proves nothing (FR-091, FR-097)."""
    intent, order = await _intent(db, who, intent_id, "view")
    return ok({**paying.intent_view(intent), "pay_state": order.pay_state, "fulfillment": order.fulfillment})


@router.post("/payments/{intent_id}/inquire")
async def inquire_payment(intent_id: uuid.UUID, user: CurrentUser = Depends(require_permission("payments", "process")), db: AsyncSession = Depends(get_db)):
    """API-041. Asks the provider now instead of waiting for the worker."""
    await _intent(db, user, intent_id, "process")
    await db.rollback()  # no open transaction while the provider answers
    await paying.settle(intent_id)
    intent, order = await _intent(db, user, intent_id, "view")
    await db.refresh(intent)
    await db.refresh(order)
    return ok({**paying.intent_view(intent), "pay_state": order.pay_state})


async def receive_callback(db: AsyncSession, provider: str, body: bytes) -> None:
    """Store first, acknowledge after (FR-093). The same event twice is one row."""
    try:
        data = json.loads(body)
        event, account, ref = str(data["event_ref"])[:80], str(data["account_ref"])[:80], str(data["merchant_ref"])[:60]
    except (ValueError, KeyError, TypeError):
        raise bad_request("INVALID_CALLBACK", "Callback fields are missing")
    digest = vault.digest(body.decode("utf-8", "replace"))
    try:
        async with db.begin_nested():
            db.add(Callback(provider=provider, account_ref=account, event_ref=event, merchant_ref=ref, digest=digest, received_at=clock.now(), state="PENDING"))
            await db.flush()
    except IntegrityError:
        old = (await db.execute(select(Callback).where(Callback.provider == provider, Callback.account_ref == account, Callback.event_ref == event))).scalar_one()
        if old.digest != digest:
            order = (await db.execute(select(Order).join(Intent, Intent.order_id == Order.id).where(Intent.merchant_ref == old.merchant_ref))).scalar_one_or_none()
            if order:
                await paying.open_case(db, order, "CALLBACK_CHANGED", f"{provider}:{account}:{event}", order.total, order.currency, details={"first": old.digest[:12], "second": digest[:12]})
    await db.commit()


async def _drain() -> None:
    try:
        await paying.drain_inbox()
    except Exception:  # the stored callback is retried by the worker
        log.exception("Callback inquiry failed")


@router.post("/webhooks/payway")
async def payway_callback(request: Request, tasks: BackgroundTasks, x_payway_hmac_sha512: str = Header(default=""), db: AsyncSession = Depends(get_db)):
    """API-039. A signed notice is only a hint to ask the provider; it never marks an order paid (FR-092, FR-094)."""
    provider = get_provider()
    body = await request.body()
    if len(body) > 16_384 or not provider.verify(body, x_payway_hmac_sha512):
        raise unauthorized("SIGNATURE_INVALID", "Callback signature is not valid")
    await receive_callback(db, provider.name, body)
    tasks.add_task(_drain)
    return {"status": "received"}


@router.post("/sandbox/payments/{intent_id}")
async def simulate_bank(intent_id: uuid.UUID, payload: SandboxIn, response: Response, who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    """Development only: plays the bank's part, then sends the same signed callback a bank would."""
    if not get_settings().is_dev:
        raise not_found("Page")
    intent, _ = await _intent(db, who, intent_id, "create")
    step = Decimal(1000) if intent.currency == "KHR" else Decimal(1)
    t = SandboxTransfer(merchant_ref=intent.merchant_ref, transfer_ref=f"SBX{uuid.uuid4().hex[:16].upper()}", account_ref=intent.receiver_ref, currency=intent.currency,
                        amount=max(intent.amount - step, Decimal("0.01")) if payload.outcome == "SHORT" else intent.amount, status="PENDING" if payload.outcome == "PENDING" else "PAID")
    db.add(t)
    await db.commit()
    if payload.callback:
        body = callback_body(f"EV-{t.transfer_ref}", t.account_ref, t.merchant_ref)
        provider = Sandbox()
        if not provider.verify(body, provider.sign(body)):
            raise AppException(500, "SANDBOX", "Sandbox signature failed")
        await receive_callback(db, provider.name, body)
        await paying.drain_inbox()
    response.headers["Cache-Control"] = "no-store"
    return ok({"transfer_ref": t.transfer_ref, "amount": show(t.amount, t.currency)})


# ------------------------------------------------------------------------------------------------ finance lists
@router.get("/payments")
async def list_payments(outlet_id: Optional[uuid.UUID] = None, user: CurrentUser = Depends(require_permission("payments", "view")), db: AsyncSession = Depends(get_db)):
    stmt = select(Payment, Order).join(Order, Order.id == Payment.order_id).join(Outlet, Outlet.id == Order.outlet_id).where(user.outlet_filter(Outlet, "payments"))
    if outlet_id:
        stmt = stmt.where(Order.outlet_id == outlet_id)
    rows = (await db.execute(stmt.order_by(Payment.verified_at.desc()).limit(200))).all()
    sums = dict((await db.execute(select(Refund.payment_id, func.sum(Refund.amount)).where(Refund.payment_id.in_([p.id for p, _ in rows]), Refund.state.notin_(("REJECTED", "FAILED"))).group_by(Refund.payment_id))).all())
    return ok([{"id": str(p.id), "order_id": str(o.id), "order_no": o.public_no, "method": p.method, "amount": show(p.amount, p.currency), "currency": p.currency, "status": p.status,
                "ref": "••••" + p.transfer_ref[-4:], "at": p.verified_at.isoformat(), "refundable": show(p.amount - Decimal(str(sums.get(p.id) or 0)), p.currency)} for p, o in rows])


@router.get("/payment-cases")
async def list_cases(outlet_id: Optional[uuid.UUID] = None, status: str = "OPEN", user: CurrentUser = Depends(require_permission("payments", "approve")), db: AsyncSession = Depends(get_db)):
    stmt = select(PaymentCase, Order.public_no).join(Outlet, Outlet.id == PaymentCase.outlet_id).outerjoin(Order, Order.id == PaymentCase.order_id).where(user.outlet_filter(Outlet, "payments", "approve"), PaymentCase.status == status)
    if outlet_id:
        stmt = stmt.where(PaymentCase.outlet_id == outlet_id)
    rows = (await db.execute(stmt.order_by(PaymentCase.created_at).limit(200))).all()
    return ok([{"id": str(c.id), "type": c.type, "order_id": str(c.order_id) if c.order_id else None, "order_no": no, "payment_id": str(c.payment_id) if c.payment_id else None, "amount": show(c.amount, c.currency),
                "currency": c.currency, "details": c.details, "status": c.status, "decision": c.decision, "version": c.version, "created_at": c.created_at.isoformat()} for c, no in rows])


@router.post("/payment-cases/{case_id}/resolve")
async def resolve_case(case_id: uuid.UUID, payload: CaseIn, request: Request, user: CurrentUser = Depends(require_permission("payments", "approve")), db: AsyncSession = Depends(get_db)):
    """Late, double or wrong transfers: ask for the money to go back, or close with the finding (FR-100)."""
    base = (await db.execute(select(PaymentCase.outlet_id, Outlet.shop_id, PaymentCase.order_id).join(Outlet, Outlet.id == PaymentCase.outlet_id).where(PaymentCase.id == case_id))).first()
    if base is None:
        raise not_found("Case")
    user.require(base.shop_id, base.outlet_id, "payments", "approve", "Case")
    if base.order_id:
        await ordering.lock_order(db, base.order_id)
    c = await lock(db, PaymentCase, case_id, "Case")
    check_version(c, payload.version)
    if c.status != "OPEN":
        raise conflict("INVALID_STATUS_TRANSITION", "This case is already closed")
    if payload.action == "REFUND":
        if c.payment_id is None:
            raise conflict("NO_PAYMENT", "There is no received money on this case")
        p = await lock(db, Payment, c.payment_id, "Payment")
        free = p.amount - await ordering.reserved_refunds(db, p.id)
        if free <= 0:
            raise conflict("REFUND_CAP", "This payment is already being refunded")
        await _new_refund(db, p, free, payload.reason, user)
    c.status, c.decision, c.decided_by, c.version = "CLOSED", f"{payload.action}: {payload.reason}", user.id, c.version + 1
    await audit(db, request, user, payload.action, "PaymentCase", c.id, base.shop_id, reason=payload.reason)
    await db.commit()
    return ok({"id": str(c.id), "status": c.status})


# ------------------------------------------------------------------------------------------------ refunds
async def _new_refund(db: AsyncSession, p: Payment, amount: Decimal, reason: str, user: CurrentUser) -> Refund:
    r = Refund(id=uuid.uuid4(), payment_id=p.id, requester_id=user.id, amount=amount, reason=reason, payout_ref=f"RF-{uuid.uuid4().hex[:20]}", state="REQUESTED", version=1)
    db.add(r)
    await db.flush()
    return r


async def _payment_scope(db: AsyncSession, user: CurrentUser, payment_id: uuid.UUID, action: str) -> Order:
    order = (await db.execute(select(Order).join(Payment, Payment.order_id == Order.id).where(Payment.id == payment_id))).scalar_one_or_none()
    if order is None:
        raise not_found("Payment")
    user.require(order.shop_id, order.outlet_id, "payments", action, "Payment")
    return order


@router.get("/refunds")
async def list_refunds(outlet_id: Optional[uuid.UUID] = None, user: CurrentUser = Depends(require_permission("payments", "view")), db: AsyncSession = Depends(get_db)):
    stmt = select(Refund, Payment, Order).join(Payment, Payment.id == Refund.payment_id).join(Order, Order.id == Payment.order_id).join(Outlet, Outlet.id == Order.outlet_id).where(user.outlet_filter(Outlet, "payments"))
    if outlet_id:
        stmt = stmt.where(Order.outlet_id == outlet_id)
    rows = (await db.execute(stmt.order_by(Refund.created_at.desc()).limit(200))).all()
    return ok([refund_view(r, p, o) for r, p, o in rows])


def refund_view(r: Refund, p: Payment, o: Order) -> Dict[str, Any]:
    return {"id": str(r.id), "payment_id": str(p.id), "order_id": str(o.id), "order_no": o.public_no, "method": p.method, "amount": show(r.amount, p.currency), "currency": p.currency,
            "reason": r.reason, "state": r.state, "requester_id": str(r.requester_id) if r.requester_id else None, "version": r.version, "created_at": r.created_at.isoformat()}


@router.post("/payments/{payment_id}/refunds", status_code=201)
async def request_refund(payment_id: uuid.UUID, payload: RefundIn, request: Request, user: CurrentUser = Depends(require_permission("payments", "create")), db: AsyncSession = Depends(get_db)):
    """API-044. The cap counts every refund already promised, including payouts with an unknown result (FR-105, FR-106)."""
    order = await ordering.lock_order(db, (await _payment_scope(db, user, payment_id, "create")).id)
    p = await lock(db, Payment, payment_id, "Payment")
    valid_amount(payload.amount, p.currency, "Refund")
    free = p.amount - await ordering.reserved_refunds(db, p.id)
    if payload.amount > free:
        raise conflict("REFUND_CAP", f"Only {show(free, p.currency)} {p.currency} can still be refunded", "ចំនួនសំណងលើសពីអ្វីដែលនៅសល់", {"refundable": show(free, p.currency)})
    r = await _new_refund(db, p, payload.amount, payload.reason, user)
    await audit(db, request, user, "REQUEST", "Refund", r.id, order.shop_id, new={"amount": r.amount}, reason=payload.reason)
    await db.commit()
    return ok(refund_view(r, p, order))


async def _confirm(db: AsyncSession, r: Refund, p: Payment, order: Order, actor: str) -> None:
    r.state, r.version = "CONFIRMED", r.version + 1
    await db.flush()
    if p.status != "APPLIED":
        return  # money that never belonged to the order does not change its payment state
    back = (await db.execute(select(func.sum(Refund.amount)).join(Payment, Payment.id == Refund.payment_id).where(Payment.order_id == order.id, Payment.status == "APPLIED", Refund.state == "CONFIRMED"))).scalar() or 0
    got = (await db.execute(select(func.sum(Payment.amount)).where(Payment.order_id == order.id, Payment.status == "APPLIED"))).scalar() or 0
    order.pay_state = "REFUNDED" if Decimal(str(back)) >= Decimal(str(got)) else "PARTIALLY_REFUNDED"
    await ordering.add_event(db, order, "REFUNDED", actor, to=order.pay_state, data={"amount": show(r.amount, order.currency)})


async def _payout(refund_id: uuid.UUID) -> str:
    """Send or look up the payout under its one reference. No answer leaves it SUBMITTED and the amount reserved."""
    async with AsyncSessionLocal() as db:
        r, p = (await db.execute(select(Refund, Payment).join(Payment, Payment.id == Refund.payment_id).where(Refund.id == refund_id))).one()
        args, name, order_id, payment_id = (r.payout_ref, p.transfer_ref, r.amount, p.currency), p.provider_ref.split(":")[0], p.order_id, p.id
    try:
        ref = await get_provider(name).refund(*args)
    except Exception:
        log.warning("Refund payout %s has no confirmed result yet", args[0])
        return "SUBMITTED"
    async with AsyncSessionLocal() as db:
        order = await ordering.lock_order(db, order_id)
        r = await lock(db, Refund, refund_id, "Refund")
        if r.state == "SUBMITTED":
            r.provider_ref = ref
            await _confirm(db, r, await lock(db, Payment, payment_id), order, "provider")
            await db.commit()
        return r.state


@router.post("/refunds/{refund_id}/approve")
async def decide_refund(refund_id: uuid.UUID, payload: DecisionIn, request: Request, user: CurrentUser = Depends(require_permission("payments", "approve")), db: AsyncSession = Depends(get_db)):
    """API-045. A second person decides. Cash leaves an open drawer, KHQR goes back through the provider."""
    pid = (await db.execute(select(Refund.payment_id).where(Refund.id == refund_id))).scalar()
    if pid is None:
        raise not_found("Refund")
    order = await ordering.lock_order(db, (await _payment_scope(db, user, pid, "approve")).id)
    r = await lock(db, Refund, refund_id, "Refund")
    p = await lock(db, Payment, pid, "Payment")
    if r.requester_id == user.id:
        raise forbidden("Someone else must approve a refund you requested")
    check_version(r, payload.version)
    if r.state != "REQUESTED":
        raise conflict("INVALID_STATUS_TRANSITION", "This refund was already decided")
    r.approver_id = user.id
    if not payload.approve:
        r.state, r.version = "REJECTED", r.version + 1
    elif p.method == "CASH":
        if payload.shift_id is None:
            raise unprocessable("SHIFT_REQUIRED", "Choose the open drawer that pays this refund", "សូមជ្រើសរើសថតលុយដែលបើក")
        shift = await open_shift(db, user, payload.shift_id, order.outlet_id, p.currency, own=False)
        if (await drawer_totals(db, shift))["EXPECTED"] < r.amount:
            raise conflict("DRAWER_SHORT", "The drawer does not hold enough cash", "ប្រាក់ក្នុងថតមិនគ្រប់")
        r.shift_id = shift.id
        await post_cash(db, shift, "REFUND", "OUT", r.amount, f"refund:{r.id}", order.id)
        await _confirm(db, r, p, order, user.ref)
    else:
        r.state, r.version = "SUBMITTED", r.version + 1
    await audit(db, request, user, "APPROVE" if payload.approve else "REJECT", "Refund", r.id, order.shop_id, new={"amount": r.amount}, reason=payload.reason)
    await db.commit()
    state = await _payout(r.id) if r.state == "SUBMITTED" else r.state
    return ok({"id": str(r.id), "state": state})


@router.post("/refunds/{refund_id}/check")
async def check_refund(refund_id: uuid.UUID, user: CurrentUser = Depends(require_permission("payments", "process")), db: AsyncSession = Depends(get_db)):
    """Look up a payout whose answer was lost. It reuses the first reference, so it cannot pay twice."""
    row = (await db.execute(select(Refund.payment_id, Refund.state).where(Refund.id == refund_id))).first()
    if row is None:
        raise not_found("Refund")
    await _payment_scope(db, user, row.payment_id, "process")
    if row.state != "SUBMITTED":
        return ok({"id": str(refund_id), "state": row.state})
    await db.rollback()
    return ok({"id": str(refund_id), "state": await _payout(refund_id)})
