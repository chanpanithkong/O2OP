"""KHQR attempts: create, inquire, apply once, expire once (M14).

Provider calls always happen outside the write transaction. Every decision is then re-checked under the order lock,
so a payment and an expiry that race each other have exactly one winner.
"""
from datetime import timedelta
from decimal import Decimal
import logging
from typing import Optional
import uuid
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.exceptions import conflict
from app.models.merchant import Outlet, ReceiverProfile
from app.models.money import Callback, Intent, Payment, PaymentCase, Sale
from app.models.orders import Order
from app.services import clock, ordering
from app.services.khqr import Inquiry, get_provider
from app.services.tx import lock, notify

log = logging.getLogger("app.payments")
LIVE = ("CREATED", "PENDING")
POLL_AT = (5, 15, 30, 60, 110)  # seconds after the attempt started (IF-P04)


async def active_receiver(db: AsyncSession, outlet_id: uuid.UUID, currency: str) -> Optional[ReceiverProfile]:
    """The sandbox receiver exists only in development: a live shop must never show a QR that no bank can settle."""
    r = (await db.execute(select(ReceiverProfile).where(ReceiverProfile.outlet_id == outlet_id, ReceiverProfile.state == "ACTIVE"))).scalar_one_or_none()
    if r is not None and r.provider == "sandbox" and not get_settings().is_dev:
        return None
    return r if r and currency in r.currencies else None


async def live_intent(db: AsyncSession, order_id: uuid.UUID) -> Optional[Intent]:
    return (await db.execute(select(Intent).where(Intent.order_id == order_id, Intent.status.in_(LIVE)))).scalar_one_or_none()


async def create_intent(db: AsyncSession, order: Order) -> Intent:
    """One live attempt per order. The caller holds the order lock."""
    r = await active_receiver(db, order.outlet_id, order.currency)
    if r is None:
        raise conflict("TENDER_UNAVAILABLE", "KHQR is not set up for this branch", "សាខានេះមិនទាន់មាន KHQR")
    s = get_settings()
    n = (await db.execute(select(func.count(Intent.id)).where(Intent.order_id == order.id))).scalar() or 0
    now = clock.now()
    intent = Intent(
        id=uuid.uuid4(), order_id=order.id, provider=r.provider, receiver_ref=r.account_ref, payee_name=r.payee_name,
        merchant_ref=f"{order.id.hex[:20].upper()}-A{n + 1}", amount=order.total, currency=order.currency, started_at=now,
        expires_at=now + timedelta(seconds=s.PAYMENT_TTL), grace_until=now + timedelta(seconds=s.PAYMENT_TTL + s.PAYMENT_GRACE), inquiries=0, status="CREATED",
    )
    db.add(intent)
    await db.flush()
    return intent


async def open_case(db: AsyncSession, order: Order, kind: str, source_ref: str, amount: Decimal, currency: str,
                    payment_id: Optional[uuid.UUID] = None, details: Optional[dict] = None) -> None:
    """One case per discrepancy, however often the evidence is repeated (FR-100)."""
    if (await db.execute(select(PaymentCase.id).where(PaymentCase.type == kind, PaymentCase.source_ref == source_ref))).first():
        return
    db.add(PaymentCase(outlet_id=order.outlet_id, order_id=order.id, payment_id=payment_id, type=kind, source_ref=source_ref, amount=amount,
                       currency=currency, details=details or {}, status="OPEN", version=1))
    await db.flush()
    await notify(db, order.shop_id, order.outlet_id, ("FINANCE", "MERCHANT_OWNER"), f"Payment needs review: {order.public_no}",
                 kind.replace("_", " ").title(), "/payments", "WARNING")


async def _apply(db: AsyncSession, intent_id: uuid.UUID, got: Inquiry) -> str:
    """Apply a provider-confirmed transfer at most once (FR-095, FR-096)."""
    order_id = (await db.execute(select(Intent.order_id).where(Intent.id == intent_id))).scalar_one()
    order = await ordering.lock_order(db, order_id)
    intent = await lock(db, Intent, intent_id, "Payment attempt")
    account = f"{intent.provider}:{got.account_ref}"
    seen = (await db.execute(select(Payment).where(Payment.provider_ref == account, Payment.transfer_ref == got.transfer_ref))).scalar_one_or_none()
    if seen is not None:
        return intent.status
    exact = (got.account_ref, got.merchant_ref, got.amount, got.currency) == (intent.receiver_ref, intent.merchant_ref, intent.amount, intent.currency)
    open_for_money = intent.status in LIVE and order.fulfillment not in ("CANCELLED", "REJECTED", "EXPIRED") and order.pay_state in ("AWAITING", "DUE_AT_COUNTER")
    good = exact and open_for_money
    payment = Payment(id=uuid.uuid4(), order_id=order.id, intent_id=intent.id, method="KHQR", provider_ref=account, transfer_ref=got.transfer_ref,
                      amount=got.amount, currency=got.currency, verified_at=clock.now(), status="APPLIED" if good else "UNAPPLIED")
    db.add(payment)
    await db.flush()
    if good:
        intent.status = "VERIFIED"
        sale = (await db.execute(select(Sale).where(Sale.order_id == order.id, Sale.status == "PENDING_QR"))).scalar_one_or_none()
        if sale:
            sale.status = "COMMITTED"
        await ordering.paid(db, order, f"provider:{intent.provider}")
    else:
        kind = "MISMATCH" if not exact else ("DUPLICATE" if order.pay_state in ordering.PAID else "LATE_FUNDS")
        if kind == "MISMATCH" and intent.status in LIVE:
            intent.status = "REVIEW"
        await open_case(db, order, kind, f"{account}:{got.transfer_ref}", got.amount, got.currency, payment.id, {
            "expected": f"{intent.amount.normalize():f} {intent.currency}", "received": f"{got.amount.normalize():f} {got.currency}",
            "receiver_matches": got.account_ref == intent.receiver_ref, "attempt": intent.merchant_ref,
        })
    await db.commit()
    return intent.status


async def settle(intent_id: uuid.UUID) -> str:
    """Ask the provider, then apply its answer. A callback or a client claim never gets here as proof (FR-094, FR-097)."""
    async with AsyncSessionLocal() as db:
        intent = (await db.execute(select(Intent).where(Intent.id == intent_id))).scalar_one()
        status, ref, provider = intent.status, intent.merchant_ref, intent.provider
    got = await get_provider(provider).inquire(ref)
    if got.status != "PAID":
        return status
    for attempt in range(2):
        async with AsyncSessionLocal() as db:
            try:
                return await _apply(db, intent_id, got)
            except IntegrityError:  # a parallel worker stored the same transfer first
                if attempt:
                    raise
    return status


async def drain_inbox() -> int:
    """Finish callbacks whose inquiry has not run yet, e.g. after a crash right behind the acknowledgment (FR-093)."""
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(select(Callback.id, Callback.merchant_ref).where(Callback.state == "PENDING").order_by(Callback.received_at).limit(50))).all()
    for cb_id, ref in rows:
        async with AsyncSessionLocal() as db:
            intent_id = (await db.execute(select(Intent.id).where(Intent.merchant_ref == ref))).scalar()
        status = await settle(intent_id) if intent_id else "UNKNOWN"
        async with AsyncSessionLocal() as db:
            cb = await lock(db, Callback, cb_id, "Callback")
            # Still unpaid at the provider: the row stays pending and is asked again until the attempt ends.
            if status not in LIVE:
                cb.state = "DONE"
            await db.commit()
    return len(rows)


async def poll_missing() -> None:
    """Look up attempts whose callback never came (FR-098)."""
    now = clock.now()
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(select(Intent).where(Intent.status.in_(LIVE), Intent.qr_payload.is_not(None)))).scalars().all()
        due = [i.id for i in rows if i.inquiries < len(POLL_AT) and (now - i.started_at).total_seconds() >= POLL_AT[i.inquiries]]
        late = (await db.execute(
            select(Intent.id).where(Intent.status == "EXPIRED", Intent.grace_until > now - timedelta(hours=24), Intent.inquiries < 12, Intent.qr_payload.is_not(None))
        )).scalars().all()
    for intent_id in [*due, *late]:
        async with AsyncSessionLocal() as db:
            i = await lock(db, Intent, intent_id, "Payment attempt")
            # Expired attempts back off: one more look each time the gap since expiry doubles.
            if i.status == "EXPIRED" and (now - i.grace_until).total_seconds() < 30 * 2 ** max(0, i.inquiries - len(POLL_AT)):
                continue
            i.inquiries += 1
            await db.commit()
        await settle(intent_id)


async def expire_order(order_id: uuid.UUID) -> bool:
    """End an unpaid attempt after the grace period and free its stock once (FR-099, BR-13B)."""
    now = clock.now()
    async with AsyncSessionLocal() as db:
        intent = await live_intent(db, order_id)
    if intent is not None:
        if intent.grace_until > now:
            return False
        if await settle(intent.id) not in LIVE:
            return False
    async with AsyncSessionLocal() as db:
        order = await ordering.lock_order(db, order_id)
        intent = await live_intent(db, order_id)
        if intent is not None:
            if intent.grace_until > clock.now():
                return False
            intent.status = "EXPIRED"
        lapsed = order.hold_until is not None and order.hold_until <= clock.now()
        if order.fulfillment == "SUBMITTED" and order.pay_state in ("AWAITING", "DUE_AT_COUNTER") and lapsed:
            await ordering.end_early(db, order, "EXPIRED", "system", "Checkout time ran out")
        await db.commit()
        return order.fulfillment == "EXPIRED"


async def expire_due() -> int:
    now = clock.now()
    async with AsyncSessionLocal() as db:
        ids = set((await db.execute(select(Order.id).where(Order.fulfillment == "SUBMITTED", Order.hold_until <= now).limit(200))).scalars())
        ids |= set((await db.execute(select(Intent.order_id).where(Intent.status.in_(LIVE), Intent.grace_until <= now).limit(200))).scalars())
    n = 0
    for oid in ids:
        try:
            n += await expire_order(oid)
        except Exception:  # one bad order must not stop the others
            log.exception("Could not expire order %s", oid)
    return n


async def run_once() -> None:
    """One pass of the payment worker. Every step is idempotent, so several workers may run it."""
    await drain_inbox()
    await poll_missing()
    await expire_due()


def intent_view(i: Intent) -> dict:
    """Safe status for the buyer. The QR disappears at the server deadline, whatever the client clock says."""
    from app.services.pricing import show

    now = clock.now()
    shown = i.status in LIVE and now < i.expires_at
    state = i.status
    if i.status in LIVE and not shown:
        state = "VERIFYING"
    return {
        "id": str(i.id), "order_id": str(i.order_id), "state": state, "amount": show(i.amount, i.currency), "currency": i.currency, "payee": i.payee_name,
        "reference": i.merchant_ref, "qr": i.qr_payload if shown else None, "expires_at": i.expires_at.isoformat(),
        "seconds_left": max(0, int((i.expires_at - now).total_seconds())) if shown else 0, "sandbox": i.provider == "sandbox",
    }


async def outlet_of(db: AsyncSession, order: Order) -> Outlet:
    return (await db.execute(select(Outlet).where(Outlet.id == order.outlet_id))).scalar_one()


__all__ = ["active_receiver", "create_intent", "expire_due", "intent_view", "live_intent", "run_once", "settle"]
