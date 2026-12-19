"""Order lifecycle: creation, events, station tickets, readiness, cancellation, handoff (M07, M09, M10, M11)."""
from datetime import timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence
import json
import uuid
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import conflict
from app.models.merchant import DiningTable, Outlet, Shop
from app.models.money import Intent, Payment, Refund, Sale
from app.models.orders import Order, OrderEvent, OrderLine, Outbox, Pickup, Receipt, Station, TaxLine, Ticket, TicketLine, WorkIssue
from app.models.stock import Hold
from app.services import clock, stock, vault
from app.services.common import assert_transition
from app.services.pricing import num, show
from app.services.tx import lock, next_daily_number, notify

# SRS Appendix H. HANDED_OFF -> COMPLETED happens by itself once the order is paid.
TRANSITIONS: Dict[str, list[str]] = {
    "SUBMITTED": ["ACCEPTED", "REJECTED", "CANCELLED", "EXPIRED"],
    "ACCEPTED": ["PREPARING", "READY", "CANCELLED"],
    "PREPARING": ["READY", "CANCELLED"],
    "READY": ["HANDED_OFF", "CANCELLED"],
    "HANDED_OFF": ["COMPLETED"],
}
PAID = ("VERIFIED", "PARTIALLY_REFUNDED")
DEFERRED = ("DUE_AT_COUNTER",)


async def lock_order(db: AsyncSession, order_id: uuid.UUID) -> Order:
    return await lock(db, Order, order_id, "Order", (selectinload(Order.lines),))


async def add_event(db: AsyncSession, order: Order, kind: str, actor: str, reason: Optional[str] = None, previous: Optional[str] = None,
                    to: Optional[str] = None, public: bool = True, data: Optional[dict] = None) -> None:
    """Append the next numbered event and its outbox row in the caller's transaction (FR-070)."""
    order.last_seq += 1
    order.version += 1
    db.add(OrderEvent(order_id=order.id, seq=order.last_seq, kind=kind, actor_ref=actor, previous=previous, next=to, reason=reason,
                      public=public, occurred_at=clock.now()))
    db.add(Outbox(aggregate_ref=f"order:{order.id}", sequence=order.last_seq, topic=f"order.{kind.lower()}",
                  payload={"order_no": order.public_no, "to": to, **(data or {})}))
    await db.flush()


async def move(db: AsyncSession, order: Order, target: str, actor: str, reason: Optional[str] = None) -> None:
    assert_transition(TRANSITIONS, order.fulfillment, target, "Order")
    was, order.fulfillment = order.fulfillment, target
    await add_event(db, order, target, actor, reason, was, target)


async def create_order(
    db: AsyncSession, outlet: Outlet, priced: Dict[str, Any], *, buyer_ref: str, source: str, mode: str, tender: str,
    table_id: Optional[uuid.UUID] = None, contact_name: Optional[str] = None, contact_phone: Optional[str] = None, note: Optional[str] = None,
) -> Order:
    """Order, lines, tax decisions and every stock hold in one transaction (FR-047). Nothing is committed here."""
    s = get_settings()
    now = clock.now()
    ttl = s.PAYMENT_TTL + s.PAYMENT_GRACE if tender == "KHQR" else s.COUNTER_HOLD_TTL
    number = await next_daily_number(db, f"O-{outlet.id.hex[:18]}", f"{outlet.code}-ORD", outlet.timezone)
    order = Order(
        id=uuid.uuid4(), shop_id=outlet.shop_id, outlet_id=outlet.id, public_no=number, buyer_ref=buyer_ref, source=source, mode=mode,
        table_id=table_id, currency=priced["currency"], tender=tender, gross=priced["gross"], discount=priced["discount"], tax=priced["tax"],
        total=priced["total"], pay_state="AWAITING" if tender == "KHQR" else "DUE_AT_COUNTER", fulfillment="SUBMITTED", exception_state="NONE",
        contact_name=contact_name, contact_cipher=vault.encrypt(contact_phone) if contact_phone else None, note=note, placed_at=now,
        hold_until=now + timedelta(seconds=ttl), last_seq=0, version=0,
    )
    order.lines = []
    db.add(order)
    await db.flush()
    needs = []
    for n, x in enumerate(priced["lines"], start=1):
        line = OrderLine(
            id=uuid.uuid4(), order_id=order.id, sku_id=x["sku_id"], line_no=n, ordered=x["qty"], fulfilled=Decimal(0), removed=False,
            gross=x["gross"], discount=x["discount"], tax=x["tax"], net=x["net"],
            snapshot={
                "sku": x["sku"], "title_km": x["title_km"], "title_en": x["title_en"], "category": x["category"], "attributes": x["attributes"],
                "unit": x["unit"], "options": x["option_names"], "unit_price": show(x["unit_price"], order.currency),
                "price_version": x["price_version"], "demand": {str(k): num(v) for k, v in (x["demand"] or {}).items()},
            },
        )
        order.lines.append(line)
        needs.append((line, x["demand"] or {}))
    await db.flush()
    for line, x in zip(order.lines, priced["lines"]):
        db.add(TaxLine(order_line_id=line.id, code=x["tax_code"], rate=x["tax_rate"], inclusive=x["tax_inclusive"], basis=x["tax_basis"],
                       amount=x["tax"], currency=order.currency, event_ref=f"order:{order.id}"))
    await stock.reserve(db, order, needs)
    await add_event(db, order, "SUBMITTED", buyer_ref, to="SUBMITTED")
    return order


# ------------------------------------------------------------------------------------------------ stations
def _route(stations: Sequence[Station], category: str) -> Optional[Station]:
    for s in stations:
        if category in (s.routing_rules or {}).get("categories", []):
            return s
    return next((s for s in stations if s.kind == "PACKING"), stations[0] if stations else None)


async def route_lines(db: AsyncSession, order: Order) -> List[tuple[Optional[Station], OrderLine]]:
    rows = (await db.execute(select(Station).where(Station.outlet_id == order.outlet_id, Station.active == True).order_by(Station.code))).scalars().all()  # noqa: E712
    return [(_route(rows, ln.snapshot["category"]), ln) for ln in order.lines if not ln.removed]


async def create_tickets(db: AsyncSession, order: Order, routed: Sequence[tuple[Optional[Station], OrderLine]]) -> None:
    """One ticket per station, only ever called once the tender gate has passed (FR-055, FR-057)."""
    by_station: Dict[uuid.UUID, List[OrderLine]] = {}
    for st, ln in routed:
        if st is None:
            raise conflict("NO_STATION", "Set up at least one work station for this branch first")
        by_station.setdefault(st.id, []).append(ln)
    for sid, lines in by_station.items():
        db.add(Ticket(order_id=order.id, station_id=sid, state="QUEUED", due_at=order.promise_at, version=1,
                      lines=[TicketLine(order_line_id=x.id, assigned_qty=x.ordered, checked_qty=Decimal(0)) for x in lines]))
    await db.flush()


async def accept(db: AsyncSession, order: Order, actor: str, minutes: int) -> None:
    if order.pay_state not in PAID + DEFERRED:
        raise conflict("TENDER_NOT_CLEARED", "Payment is not verified yet, so this order cannot be prepared", "ការទូទាត់មិនទាន់បានផ្ទៀងផ្ទាត់")
    order.promise_at = clock.now() + timedelta(minutes=minutes)
    order.original_promise_at = order.original_promise_at or order.promise_at
    await move(db, order, "ACCEPTED", actor)
    await stock.allocate(db, order)
    order.hold_until = None
    await create_tickets(db, order, await route_lines(db, order))


async def open_issues(db: AsyncSession, order_id: uuid.UUID) -> int:
    return (await db.execute(select(func.count(WorkIssue.id)).where(WorkIssue.order_id == order_id, WorkIssue.state != "CLOSED"))).scalar() or 0


async def maybe_ready(db: AsyncSession, order: Order, actor: str) -> bool:
    """Ready only when every station is done and no exception is open (FR-061)."""
    if order.fulfillment not in ("ACCEPTED", "PREPARING"):
        return False
    states = (await db.execute(select(Ticket.state).where(Ticket.order_id == order.id))).scalars().all()
    if any(x not in ("COMPLETE", "CANCELLED") for x in states) or await open_issues(db, order.id):
        return False
    await move(db, order, "READY", actor)
    db.add(Pickup(order_id=order.id, code_hash=vault.keyed("code", vault.pickup_code(str(order.id))), tries=0,
                  expires_at=clock.now() + timedelta(seconds=get_settings().PICKUP_CODE_TTL)))
    await notify(db, order.shop_id, order.outlet_id, ("CASHIER",), f"Ready: {order.public_no}", "All stations finished", "/orders")
    return True


async def finish_if_settled(db: AsyncSession, order: Order, actor: str) -> None:
    if order.fulfillment == "HANDED_OFF" and order.pay_state in PAID:
        await move(db, order, "COMPLETED", actor)


async def hand_off(db: AsyncSession, order: Order, actor: str, user_id: uuid.UUID, reason: Optional[str] = None) -> None:
    """The single successful handoff (BR-11A). The caller holds the order lock."""
    p = (await db.execute(select(Pickup).where(Pickup.order_id == order.id).with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
    if p is None or order.fulfillment != "READY":
        code = "ALREADY_RELEASED" if order.fulfillment in ("HANDED_OFF", "COMPLETED") else "NOT_READY"
        raise conflict(code, "This order was already handed over" if code == "ALREADY_RELEASED" else "This order is not ready yet",
                       "ការបញ្ជាទិញនេះបានប្រគល់រួចហើយ" if code == "ALREADY_RELEASED" else "ការបញ្ជាទិញមិនទាន់រួចរាល់")
    p.released_at, p.verified_by = clock.now(), user_id
    for ln in order.lines:
        if not ln.removed:
            ln.fulfilled = ln.ordered
    await move(db, order, "HANDED_OFF", actor, reason)
    await finish_if_settled(db, order, actor)


# ------------------------------------------------------------------------------------------------ ending early
async def request_refund(db: AsyncSession, order: Order, amount: Decimal, reason: str, requester: Optional[uuid.UUID] = None) -> None:
    """Open a reviewable refund against applied payments (BR-09B). No money moves here."""
    rows = (await db.execute(select(Payment).where(Payment.order_id == order.id, Payment.status == "APPLIED").with_for_update())).scalars().all()
    for p in rows:
        free = p.amount - await reserved_refunds(db, p.id)
        take = min(free, amount)
        if take > 0:
            db.add(Refund(payment_id=p.id, requester_id=requester, amount=take, reason=reason, payout_ref=f"RF-{uuid.uuid4().hex[:20]}", state="REQUESTED", version=1))
            amount -= take
    await db.flush()
    await notify(db, order.shop_id, order.outlet_id, ("FINANCE", "MERCHANT_OWNER"), f"Refund to review: {order.public_no}", reason, "/payments", "WARNING")


async def reserved_refunds(db: AsyncSession, payment_id: uuid.UUID) -> Decimal:
    """Everything already promised back, including payouts whose result is unknown (FR-106)."""
    total = (await db.execute(select(func.sum(Refund.amount)).where(Refund.payment_id == payment_id, Refund.state.notin_(("REJECTED", "FAILED"))))).scalar()
    return Decimal(str(total or 0))


async def end_early(db: AsyncSession, order: Order, target: str, actor: str, reason: str) -> None:
    """Reject, cancel or expire. Frees unissued stock once; issued goods go to a disposition review (FR-071)."""
    issued = (await db.execute(select(Hold).where(Hold.order_id == order.id, Hold.state == "CONSUMED"))).scalars().all()
    await stock.release(db, order)
    await move(db, order, target, actor, reason)
    order.hold_until = None
    for t in (await db.execute(select(Ticket).where(Ticket.order_id == order.id, Ticket.state != "COMPLETE"))).scalars():
        t.state, t.version = "CANCELLED", t.version + 1
    for w in (await db.execute(select(WorkIssue).where(WorkIssue.order_id == order.id, WorkIssue.kind == "SHORTAGE", WorkIssue.state != "CLOSED"))).scalars():
        w.state, w.remedy, w.closed_at, w.version = "CLOSED", "ORDER_ENDED", clock.now(), w.version + 1
    for i in (await db.execute(select(Intent).where(Intent.order_id == order.id, Intent.status.in_(("CREATED", "PENDING"))))).scalars():
        i.status = "EXPIRED"  # money that still arrives becomes a LATE_FUNDS case
    sale = (await db.execute(select(Sale).where(Sale.order_id == order.id, Sale.status == "PENDING_QR"))).scalar_one_or_none()
    if sale:
        sale.status = "EXPIRED"
    if order.pay_state in PAID:
        await request_refund(db, order, order.total, f"{target.title()}: {reason}")
    else:
        order.pay_state = "EXPIRED" if target == "EXPIRED" else "VOID"
    await db.flush()
    order.exception_state = "OPEN" if issued or await open_issues(db, order.id) else "NONE"
    if issued:
        db.add(WorkIssue(outlet_id=order.outlet_id, order_id=order.id, kind="DISPOSITION", reason="Goods were already issued when the order ended",
                         details={"holds": [str(h.id) for h in issued]}, state="OPEN", version=1))
    await db.flush()


async def paid(db: AsyncSession, order: Order, actor: str) -> None:
    """Common follow-up once money is verified: receipt, events and, for POS, immediate fulfilment."""
    order.pay_state = "VERIFIED"
    await add_event(db, order, "PAYMENT_VERIFIED", actor, to="VERIFIED")
    await write_receipt(db, order)
    if order.fulfillment == "SUBMITTED":
        await stock.allocate(db, order)
        order.hold_until = None
    if order.source == "POS" and order.fulfillment == "SUBMITTED":
        await start_counter_sale(db, order, actor)
    else:
        if order.fulfillment == "SUBMITTED":
            await notify(db, order.shop_id, order.outlet_id, ("CASHIER", "MERCHANT_OWNER"), f"New paid order {order.public_no}", "Payment verified", "/orders")
        await finish_if_settled(db, order, actor)


async def start_counter_sale(db: AsyncSession, order: Order, actor: str) -> None:
    """Shelf goods leave with the buyer at once; drinks and food still go to their stations."""
    routed = await route_lines(db, order)
    made = [(st, ln) for st, ln in routed if st is not None and st.kind in ("KITCHEN", "BAR")]
    direct = [ln for st, ln in routed if st is None or st.kind not in ("KITCHEN", "BAR")]
    if direct:
        await stock.issue(db, order, [ln.id for ln in direct])
    now = clock.now()
    order.promise_at = order.original_promise_at = now + timedelta(minutes=10) if made else now
    await move(db, order, "ACCEPTED", actor)
    if made:
        await create_tickets(db, order, made)
        return
    for ln in order.lines:
        ln.fulfilled = ln.ordered
    await move(db, order, "READY", actor)
    await move(db, order, "HANDED_OFF", actor)
    await finish_if_settled(db, order, actor)


# ------------------------------------------------------------------------------------------------ receipt and views
async def write_receipt(db: AsyncSession, order: Order) -> Receipt:
    """Freeze the content once, so later catalog edits or reprints cannot change it (FR-023, FR-086)."""
    old = (await db.execute(select(Receipt).where(Receipt.order_id == order.id, Receipt.revision == 1))).scalar_one_or_none()
    if old:
        return old
    outlet = (await db.execute(select(Outlet).where(Outlet.id == order.outlet_id))).scalar_one()
    shop = (await db.execute(select(Shop).where(Shop.id == order.shop_id))).scalar_one()
    pays = (await db.execute(select(Payment).where(Payment.order_id == order.id, Payment.status == "APPLIED"))).scalars().all()
    sale = (await db.execute(select(Sale).where(Sale.order_id == order.id))).scalar_one_or_none()
    table = (await db.execute(select(DiningTable.label).where(DiningTable.id == order.table_id))).scalar() if order.table_id else None
    c = order.currency
    content = {
        "shop_km": shop.name_km, "shop_en": shop.name_en, "outlet": outlet.code, "outlet_km": outlet.name_km, "outlet_en": outlet.name_en,
        "address": outlet.address, "phone": outlet.phone, "order_no": order.public_no, "mode": order.mode, "table": table,
        "time": clock.local(clock.now(), outlet.timezone).strftime("%Y-%m-%d %H:%M"), "currency": c,
        "lines": [
            {"title_km": x.snapshot["title_km"], "title_en": x.snapshot["title_en"], "qty": num(x.ordered), "unit_price": x.snapshot["unit_price"],
             "options": x.snapshot["options"], "attributes": x.snapshot["attributes"], "gross": show(x.gross, c)}
            for x in order.lines if not x.removed
        ],
        "gross": show(order.gross, c), "discount": show(order.discount, c), "tax": show(order.tax, c), "total": show(order.total, c),
        "tenders": [{"method": p.method, "amount": show(p.amount, c), "ref": "••••" + p.transfer_ref[-4:]} for p in pays],
        "received": show(sale.received, c) if sale else None, "change": show(sale.change, c) if sale else None,
    }
    row = Receipt(order_id=order.id, revision=1, content=content, checksum=vault.digest(json.dumps(content, sort_keys=True, ensure_ascii=False)), copies=0)
    db.add(row)
    await db.flush()
    return row


def order_view(order: Order, outlet: Outlet, table: Optional[str], audience: str) -> Dict[str, Any]:
    """Role-filtered order JSON. audience: buyer | staff | station (station staff never get contact details, FR-058)."""
    c = order.currency
    d: Dict[str, Any] = {
        "id": str(order.id), "order_no": order.public_no, "outlet_id": str(outlet.id), "outlet": outlet.code, "outlet_name_km": outlet.name_km,
        "outlet_name_en": outlet.name_en, "source": order.source, "mode": order.mode, "table_id": str(order.table_id) if order.table_id else None,
        "table": table, "currency": c, "tender": order.tender, "pay_state": order.pay_state, "fulfillment": order.fulfillment,
        "exception_state": order.exception_state, "gross": show(order.gross, c), "discount": show(order.discount, c), "tax": show(order.tax, c),
        "total": show(order.total, c), "note": order.note, "placed_at": order.placed_at.isoformat(), "version": order.version, "last_seq": order.last_seq,
        "hold_until": order.hold_until.isoformat() if order.hold_until else None,
        "promise_at": order.promise_at.isoformat() if order.promise_at else None,
        "original_promise_at": order.original_promise_at.isoformat() if order.original_promise_at else None,
        "lines": [
            {"id": str(x.id), "sku_id": str(x.sku_id), "sku": x.snapshot["sku"], "title_km": x.snapshot["title_km"], "title_en": x.snapshot["title_en"],
             "attributes": x.snapshot["attributes"], "options": x.snapshot["options"], "qty": num(x.ordered), "fulfilled": num(x.fulfilled),
             "removed": x.removed, "unit_price": x.snapshot["unit_price"], "gross": show(x.gross, c), "net": show(x.net, c)}
            for x in order.lines
        ],
    }
    if audience == "staff":
        d["contact_name"] = order.contact_name
        d["contact_phone"] = vault.decrypt(order.contact_cipher) if order.contact_cipher else None
    return d


async def events_after(db: AsyncSession, order_id: uuid.UUID, after: int, public_only: bool) -> List[Dict[str, Any]]:
    stmt = select(OrderEvent).where(OrderEvent.order_id == order_id, OrderEvent.seq > after).order_by(OrderEvent.seq)
    out = []
    for e in (await db.execute(stmt)).scalars():
        hidden = public_only and not e.public
        out.append({"seq": e.seq, "kind": "UPDATED" if hidden else e.kind, "previous": None if hidden else e.previous, "next": None if hidden else e.next,
                    "reason": None if hidden else e.reason, "actor": None if public_only else e.actor_ref, "at": e.occurred_at.isoformat()})
    return out

