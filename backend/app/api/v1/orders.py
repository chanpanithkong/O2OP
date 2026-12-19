"""M09 orders, M10 station work, M11 collection and table handoff, receipts."""
from datetime import timedelta
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional
import uuid
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import Buyer, CurrentUser, get_principal, require_permission
from app.core.exceptions import conflict, not_found, unprocessable
from app.models.auth import User
from app.models.catalog import Sku
from app.models.merchant import DiningTable, Outlet, Shop
from app.models.money import Intent, Payment, Refund
from app.models.orders import Order, OrderLine, Pickup, Receipt, Station, Ticket, TicketLine, WorkIssue
from app.models.stock import Hold, Movement
from app.schemas.common import ok
from app.services import clock, ordering, paying, stock, vault
from app.services.common import paginate
from app.services.pricing import num, show
from app.services.tx import audit, check_version, lock, notify

router = APIRouter(tags=["Orders and station work"])
PICKUP_TRIES = 5
ENDED = ("REJECTED", "CANCELLED", "EXPIRED", "COMPLETED")


class TransitionIn(BaseModel):
    event: Literal["ACCEPT", "REJECT", "CANCEL", "PROMISE", "CHANGE_TABLE"]
    version: int
    reason: Optional[str] = Field(default=None, max_length=300)
    minutes: Optional[int] = Field(default=None, ge=1, le=480)
    table_id: Optional[uuid.UUID] = None


class ReleaseIn(BaseModel):
    mode: Literal["PICKUP", "TABLE", "COUNTER"]
    code: Optional[str] = Field(default=None, pattern=r"^\d{6}$")
    table_id: Optional[uuid.UUID] = None
    override_reason: Optional[str] = Field(default=None, min_length=5, max_length=300)


class IssueIn(BaseModel):
    kind: Literal["SHORTAGE", "OTHER"] = "SHORTAGE"
    line_ids: List[uuid.UUID] = Field(default_factory=list, max_length=100)
    reason: str = Field(..., min_length=3, max_length=500)


class ConsentIn(BaseModel):
    version: int
    choice: Literal["REMOVE_ITEMS", "CANCEL_ORDER"]


class ResolveIn(BaseModel):
    version: int
    remedy: Literal["RESTOCK", "WASTE", "FOUND", "DONE"]
    reason: str = Field(..., min_length=3, max_length=500)


class VersionIn(BaseModel):
    version: int


class ScanIn(BaseModel):
    code: str = Field(..., min_length=1, max_length=40)
    qty: Decimal = Field(default=Decimal(1), gt=0, le=999, max_digits=9, decimal_places=3)


class CompleteIn(BaseModel):
    version: int
    checked_lines: List[uuid.UUID] = Field(default_factory=list, max_length=100)


# ------------------------------------------------------------------------------------------------ access helpers
def may_read(who: CurrentUser | Buyer, order: Order, module: str = "orders", action: str = "view") -> None:
    if isinstance(who, Buyer):
        if order.buyer_ref not in who.refs:
            raise not_found("Order")
    else:
        who.require(order.shop_id, order.outlet_id, module, action, "Order")


async def find_order(db: AsyncSession, who: CurrentUser | Buyer, order_id: uuid.UUID, module: str = "orders", action: str = "view") -> Order:
    order = (await db.execute(select(Order).options(selectinload(Order.lines)).where(Order.id == order_id))).scalar_one_or_none()
    if order is None:
        raise not_found("Order")
    may_read(who, order, module, action)
    return order


async def table_label(db: AsyncSession, table_id: Optional[uuid.UUID]) -> Optional[str]:
    return (await db.execute(select(DiningTable.label).where(DiningTable.id == table_id))).scalar() if table_id else None


def issue_view(i: WorkIssue) -> Dict[str, Any]:
    return {"id": str(i.id), "order_id": str(i.order_id) if i.order_id else None, "kind": i.kind, "reason": i.reason, "state": i.state, "remedy": i.remedy,
            "lines": (i.details or {}).get("lines", []), "version": i.version, "created_at": i.created_at.isoformat()}


async def full_view(db: AsyncSession, order: Order, who: CurrentUser | Buyer, after: int = 0) -> Dict[str, Any]:
    buyer = isinstance(who, Buyer)
    outlet = await paying.outlet_of(db, order)
    d = ordering.order_view(order, outlet, await table_label(db, order.table_id), "buyer" if buyer else "staff")
    d["events"] = await ordering.events_after(db, order.id, after, public_only=buyer)
    issues = (await db.execute(select(WorkIssue).where(WorkIssue.order_id == order.id).order_by(WorkIssue.created_at))).scalars().all()
    d["issues"] = [issue_view(i) for i in issues if not buyer or i.kind == "SHORTAGE"]
    intent = (await db.execute(select(Intent).where(Intent.order_id == order.id).order_by(Intent.started_at.desc()).limit(1))).scalar_one_or_none()
    d["payment"] = paying.intent_view(intent) if intent else None
    pays = (await db.execute(select(Payment).where(Payment.order_id == order.id).order_by(Payment.verified_at))).scalars().all()
    refunds = (await db.execute(select(Refund).where(Refund.payment_id.in_([p.id for p in pays])))).scalars().all() if pays else []
    d["refunds"] = [{"id": str(r.id), "amount": show(r.amount, order.currency), "state": r.state, "reason": r.reason} for r in refunds]
    d["has_receipt"] = (await db.execute(select(Receipt.id).where(Receipt.order_id == order.id).limit(1))).first() is not None
    if buyer:
        shop = (await db.execute(select(Shop).where(Shop.id == order.shop_id))).scalar_one()
        d["shop"] = {"slug": shop.slug, "name_km": shop.name_km, "name_en": shop.name_en}
        d["can_cancel"] = order.fulfillment == "SUBMITTED"
        show_code = order.mode == "PICKUP" and order.fulfillment == "READY" and order.pay_state in ordering.PAID
        d["pickup_code"] = vault.pickup_code(str(order.id)) if show_code else None
    else:
        d["payments"] = [{"id": str(p.id), "method": p.method, "amount": show(p.amount, p.currency), "status": p.status, "at": p.verified_at.isoformat()} for p in pays]
        tickets = (await db.execute(select(Ticket, Station.code).join(Station, Station.id == Ticket.station_id).where(Ticket.order_id == order.id).order_by(Station.code))).all()
        d["tickets"] = [{"id": str(t.id), "station": code, "state": t.state} for t, code in tickets]
    return d


# ------------------------------------------------------------------------------------------------ order board
@router.get("/orders")
async def list_orders(
    outlet_id: Optional[uuid.UUID] = None, state: Optional[str] = None, q: Optional[str] = Query(default=None, max_length=60),
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("orders", "view")), db: AsyncSession = Depends(get_db),
):
    stmt = select(Order).options(selectinload(Order.lines)).join(Outlet, Outlet.id == Order.outlet_id).where(user.outlet_filter(Outlet, "orders")).order_by(Order.placed_at.desc(), Order.id)
    if outlet_id:
        stmt = stmt.where(Order.outlet_id == outlet_id)
    if state == "open":
        stmt = stmt.where(or_(Order.fulfillment.notin_(ENDED), Order.exception_state == "OPEN"))
    elif state:
        stmt = stmt.where(Order.fulfillment.in_(state.upper().split(",")))
    if q:
        stmt = stmt.where(or_(Order.public_no.ilike(f"%{q.strip()}%"), Order.contact_name.ilike(f"%{q.strip()}%")))
    rows, total, page, page_size = await paginate(db, stmt, page, page_size)
    outlets = {o.id: o for o in (await db.execute(select(Outlet).where(Outlet.id.in_({r.outlet_id for r in rows})))).scalars()}
    labels = dict((await db.execute(select(DiningTable.id, DiningTable.label).where(DiningTable.id.in_({r.table_id for r in rows if r.table_id})))).all())
    return ok([ordering.order_view(r, outlets[r.outlet_id], labels.get(r.table_id), "staff") for r in rows], page=page, page_size=page_size, total=total)


@router.get("/orders/{order_id}")
async def get_order(order_id: uuid.UUID, after: int = Query(0, ge=0), who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    """API-024. `after` returns only the events a client has missed, in order (FR-070)."""
    return ok(await full_view(db, await find_order(db, who, order_id), who, after))


@router.post("/orders/{order_id}/transitions")
async def transition(order_id: uuid.UUID, payload: TransitionIn, request: Request, who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    """API-025. Every change names the version it was based on, so two people cannot overwrite each other."""
    action = {"ACCEPT": "process", "REJECT": "process", "CANCEL": "cancel", "PROMISE": "update", "CHANGE_TABLE": "update"}[payload.event]
    await find_order(db, who, order_id, "orders", action)
    if isinstance(who, Buyer) and payload.event != "CANCEL":
        raise not_found("Order")
    if payload.event in ("REJECT", "PROMISE", "CHANGE_TABLE") or (payload.event == "CANCEL" and isinstance(who, CurrentUser)):
        if not payload.reason or len(payload.reason.strip()) < 3:
            raise unprocessable("REASON_REQUIRED", "Give a short reason", "សូមបញ្ជាក់មូលហេតុ")
    order = await ordering.lock_order(db, order_id)
    check_version(order, payload.version)
    if payload.event == "ACCEPT":
        await ordering.accept(db, order, who.ref, payload.minutes or 15)
    elif payload.event == "REJECT":
        await ordering.end_early(db, order, "REJECTED", who.ref, payload.reason)
    elif payload.event == "CANCEL":
        if isinstance(who, Buyer) and order.fulfillment != "SUBMITTED":
            raise conflict("ALREADY_ACCEPTED", "The shop already started this order. Please ask the staff.", "ហាងបានចាប់ផ្តើមរៀបចំហើយ សូមសួរបុគ្គលិក")
        await ordering.end_early(db, order, "CANCELLED", who.ref, payload.reason or "Cancelled by the customer")
    elif payload.event == "PROMISE":
        if order.fulfillment not in ("ACCEPTED", "PREPARING") or not payload.minutes:
            raise conflict("INVALID_STATUS_TRANSITION", "Only an order in preparation can get a new ready time")
        order.promise_at = clock.now() + timedelta(minutes=payload.minutes)  # original_promise_at stays as first given
        for t in (await db.execute(select(Ticket).where(Ticket.order_id == order.id, Ticket.state.in_(("QUEUED", "WORKING"))))).scalars():
            t.due_at = order.promise_at
        await ordering.add_event(db, order, "PROMISE_CHANGED", who.ref, payload.reason, data={"promise_at": order.promise_at.isoformat()})
    else:
        if order.mode != "TABLE" or order.fulfillment in ENDED + ("HANDED_OFF",):
            raise conflict("INVALID_STATUS_TRANSITION", "The table of this order can no longer change")
        label = (await db.execute(select(DiningTable.label).where(DiningTable.id == payload.table_id, DiningTable.outlet_id == order.outlet_id))).scalar()
        if label is None:
            raise not_found("Table")
        was = await table_label(db, order.table_id)
        order.table_id = payload.table_id
        await ordering.add_event(db, order, "TABLE_CHANGED", who.ref, payload.reason, was, label)
    if isinstance(who, CurrentUser):
        await audit(db, request, who, payload.event, "Order", order.id, order.shop_id, reason=payload.reason)
    await db.commit()
    return ok(await full_view(db, order, who))


@router.post("/orders/{order_id}/release")
async def release_order(order_id: uuid.UUID, payload: ReleaseIn, request: Request, user: CurrentUser = Depends(require_permission("orders", "process")), db: AsyncSession = Depends(get_db)):
    """API-029. The goods leave exactly once, against a code or the right table (FR-064, FR-065, FR-072)."""
    await find_order(db, user, order_id, "orders", "process")
    order = await ordering.lock_order(db, order_id)
    if payload.mode != order.mode:
        raise conflict("MODE_MISMATCH", "This order uses a different handover method")
    reason = None
    if order.fulfillment == "READY" and order.mode == "PICKUP":
        if order.pay_state not in ordering.PAID:
            raise conflict("TENDER_NOT_CLEARED", "Take the payment before handing over", "សូមទទួលប្រាក់មុនប្រគល់ទំនិញ")
        p = (await db.execute(select(Pickup).where(Pickup.order_id == order.id).with_for_update().execution_options(populate_existing=True))).scalar_one()
        if payload.override_reason:
            user.require(order.shop_id, order.outlet_id, "pos", "approve", "Order")
            reason = f"Released without code: {payload.override_reason}"
        elif p.tries >= PICKUP_TRIES or p.expires_at <= clock.now():
            raise conflict("CODE_LOCKED", "This pickup code is locked. The owner can release the order with a reason.", "កូដនេះត្រូវបានចាក់សោ សូមហៅម្ចាស់ហាង")
        elif not payload.code or not vault.same(p.code_hash, vault.keyed("code", payload.code)):
            p.tries += 1
            await db.commit()
            raise unprocessable("CODE_INVALID", "The pickup code does not match", "កូដមិនត្រឹមត្រូវ")
    if order.mode == "TABLE" and payload.table_id != order.table_id:
        raise conflict("TABLE_MISMATCH", f"This order belongs to table {await table_label(db, order.table_id)}", "ការបញ្ជាទិញនេះជារបស់តុផ្សេង")
    await ordering.hand_off(db, order, user.ref, user.id, reason)
    await audit(db, request, user, "RELEASE", "Order", order.id, order.shop_id, reason=reason)
    await db.commit()
    return ok(await full_view(db, order, user))


# ------------------------------------------------------------------------------------------------ exceptions
async def refresh_exception(db: AsyncSession, order: Order) -> None:
    await db.flush()
    order.exception_state = "OPEN" if await ordering.open_issues(db, order.id) else "NONE"


@router.post("/orders/{order_id}/issues", status_code=201)
async def open_issue(order_id: uuid.UUID, payload: IssueIn, request: Request, who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    """API-064. A shortage waits for the buyer's answer; nothing is swapped or charged meanwhile (FR-062)."""
    base = (await db.execute(select(Order).where(Order.id == order_id))).scalar_one_or_none()
    if base is None:
        raise not_found("Order")
    kitchen = isinstance(who, CurrentUser) and who.allowed(base.shop_id, base.outlet_id, "kitchen", "process")
    if not kitchen:
        may_read(who, base, "orders", "process")
    if isinstance(who, Buyer) and payload.kind != "OTHER":
        raise unprocessable("INVALID_INPUT", "Describe the problem instead")
    order = await ordering.lock_order(db, order_id)
    lines = [x for x in order.lines if x.id in set(payload.line_ids) and not x.removed]
    if len(lines) != len(set(payload.line_ids)):
        raise not_found("Order line")
    if payload.kind == "SHORTAGE":
        if order.fulfillment not in ("ACCEPTED", "PREPARING") or not lines:
            raise conflict("INVALID_STATUS_TRANSITION", "Mark missing items while the order is being prepared")
        pending = (await db.execute(select(WorkIssue).where(WorkIssue.order_id == order.id, WorkIssue.kind == "SHORTAGE", WorkIssue.state != "CLOSED"))).first()
        if pending:
            raise conflict("ISSUE_OPEN", "The customer is already deciding about missing items")
    i = WorkIssue(id=uuid.uuid4(), outlet_id=order.outlet_id, order_id=order.id, kind=payload.kind, reason=payload.reason, version=1,
                  owner_id=who.id if isinstance(who, CurrentUser) else None, state="AWAITING_CONSENT" if payload.kind == "SHORTAGE" else "OPEN",
                  details={"lines": [{"id": str(x.id), "title_km": x.snapshot["title_km"], "title_en": x.snapshot["title_en"], "qty": num(x.ordered), "net": show(x.net, order.currency)} for x in lines]})
    db.add(i)
    order.exception_state = "OPEN"
    await ordering.add_event(db, order, "ISSUE_OPENED", who.ref, payload.reason)
    if isinstance(who, CurrentUser):
        await audit(db, request, who, "ISSUE", "Order", order.id, order.shop_id, reason=payload.reason)
    else:
        await notify(db, order.shop_id, order.outlet_id, ("CASHIER", "MERCHANT_OWNER"), f"Customer reported a problem: {order.public_no}", payload.reason, "/orders", "WARNING")
    await db.commit()
    return ok(issue_view(i))


@router.get("/issues")
async def list_issues(outlet_id: Optional[uuid.UUID] = None, user: CurrentUser = Depends(require_permission("orders", "view")), db: AsyncSession = Depends(get_db)):
    stmt = select(WorkIssue, Order.public_no).join(Outlet, Outlet.id == WorkIssue.outlet_id).outerjoin(Order, Order.id == WorkIssue.order_id).where(user.outlet_filter(Outlet, "orders"), WorkIssue.state != "CLOSED")
    if outlet_id:
        stmt = stmt.where(WorkIssue.outlet_id == outlet_id)
    return ok([{**issue_view(i), "order_no": no, "details": i.details} for i, no in (await db.execute(stmt.order_by(WorkIssue.created_at).limit(200))).all()])


async def _issue(db: AsyncSession, issue_id: uuid.UUID) -> tuple[WorkIssue, Optional[Order]]:
    """Order first, then the issue, like every other path."""
    oid = (await db.execute(select(WorkIssue.order_id).where(WorkIssue.id == issue_id))).first()
    if oid is None:
        raise not_found("Issue")
    order = await ordering.lock_order(db, oid[0]) if oid[0] else None
    return await lock(db, WorkIssue, issue_id, "Issue"), order


def _close(i: WorkIssue, remedy: str) -> None:
    i.state, i.remedy, i.closed_at, i.version = "CLOSED", remedy, clock.now(), i.version + 1


@router.post("/issues/{issue_id}/consent")
async def answer_shortage(issue_id: uuid.UUID, payload: ConsentIn, who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    """The buyer drops the missing items (and their price) or ends the order. Staff cannot answer for them."""
    i, order = await _issue(db, issue_id)
    if not isinstance(who, Buyer) or order is None or order.buyer_ref not in who.refs:
        raise not_found("Issue")
    check_version(i, payload.version)
    if i.state != "AWAITING_CONSENT":
        raise conflict("INVALID_STATUS_TRANSITION", "This question was already answered")
    if await paying.live_intent(db, order.id):
        raise conflict("TENDER_UNRESOLVED", "Finish or wait for the open payment first", "សូមរង់ចាំការទូទាត់ដែលកំពុងដំណើរការ")
    gone = {uuid.UUID(x["id"]) for x in i.details["lines"]}
    left = [x for x in order.lines if not x.removed and x.id not in gone]
    _close(i, payload.choice)
    if payload.choice == "CANCEL_ORDER" or not left:
        await ordering.end_early(db, order, "CANCELLED", who.ref, "Customer cancelled because items are missing")
    else:
        await drop_lines(db, order, [x for x in order.lines if x.id in gone], who.ref)
        await refresh_exception(db, order)
        await ordering.maybe_ready(db, order, "system")
    await db.commit()
    return ok(await full_view(db, order, who))


async def drop_lines(db: AsyncSession, order: Order, lines: List[OrderLine], actor: str) -> None:
    ids = [x.id for x in lines]
    issued = (await db.execute(select(Hold.id).where(Hold.order_line_id.in_(ids), Hold.state == "CONSUMED"))).scalars().all()
    await stock.release(db, order, ids)
    back = Decimal(0)
    for x in lines:
        x.removed = True
        order.gross -= x.gross
        order.discount -= x.discount
        order.tax -= x.tax
        order.total -= x.net
        back += x.net
    for t in (await db.execute(select(Ticket).options(selectinload(Ticket.lines)).where(Ticket.order_id == order.id, Ticket.state.in_(("QUEUED", "WORKING"))))).scalars():
        kept = [tl for tl in t.lines if tl.order_line_id not in ids]
        if len(kept) != len(t.lines):
            t.version += 1
            if kept:
                for tl in [tl for tl in t.lines if tl.order_line_id in ids]:
                    t.lines.remove(tl)
            else:
                t.state = "CANCELLED"
    await ordering.add_event(db, order, "ITEMS_REMOVED", actor, "Missing items removed with the customer's consent", data={"total": show(order.total, order.currency)})
    if order.pay_state in ordering.PAID and back > 0:
        await ordering.request_refund(db, order, back, "Missing items")
    if issued:
        db.add(WorkIssue(outlet_id=order.outlet_id, order_id=order.id, kind="DISPOSITION", reason="Goods of a removed item were already issued",
                         details={"holds": [str(h) for h in issued]}, state="OPEN", version=1))


@router.post("/issues/{issue_id}/resolve")
async def resolve_issue(issue_id: uuid.UUID, payload: ResolveIn, request: Request, user: CurrentUser = Depends(require_permission("orders", "process")), db: AsyncSession = Depends(get_db)):
    """Staff close: returned goods go back on the shelf or are written off; a missing item can turn up again."""
    base = (await db.execute(select(WorkIssue.outlet_id, Outlet.shop_id).join(Outlet, Outlet.id == WorkIssue.outlet_id).where(WorkIssue.id == issue_id))).first()
    if base is None:
        raise not_found("Issue")
    user.require(base.shop_id, base.outlet_id, "orders", "process", "Issue")
    i, order = await _issue(db, issue_id)
    check_version(i, payload.version)
    allowed = {"DISPOSITION": ("RESTOCK", "WASTE"), "SHORTAGE": ("FOUND",), "ALLOCATION": ("DONE",), "OTHER": ("DONE",)}[i.kind]
    if i.state == "CLOSED" or payload.remedy not in allowed:
        raise conflict("INVALID_STATUS_TRANSITION", f"Choose one of: {', '.join(allowed)}" if i.state != "CLOSED" else "This issue is already closed")
    if payload.remedy == "RESTOCK":
        holds = (await db.execute(select(Hold).where(Hold.id.in_([uuid.UUID(h) for h in i.details["holds"]])))).scalars().all()
        for h in sorted(holds, key=lambda h: str(h.balance_id)):
            m = (await db.execute(select(Movement).where(Movement.source_ref == f"hold:{h.id}", Movement.reason == "ISSUE"))).scalar_one()
            sku_id = (await db.execute(select(stock.Balance.sku_id).where(stock.Balance.id == h.balance_id))).scalar_one()
            await stock.adjust(db, i.outlet_id, sku_id, h.qty, "RETURN", f"return:{h.id}", payload.reason, order.id, m.id, user.id)
    _close(i, payload.remedy)
    if order is not None:
        await refresh_exception(db, order)
        await ordering.add_event(db, order, "ISSUE_CLOSED", user.ref, payload.reason, public=i.kind == "SHORTAGE")
        await ordering.maybe_ready(db, order, "system")
    await audit(db, request, user, payload.remedy, "WorkIssue", i.id, base.shop_id, reason=payload.reason)
    await db.commit()
    return ok(issue_view(i))


# ------------------------------------------------------------------------------------------------ station work
async def ticket_views(db: AsyncSession, tickets: List[Ticket]) -> List[Dict[str, Any]]:
    """What a station needs and nothing private: no phone, no name, no address (FR-058)."""
    if not tickets:
        return []
    orders = {o.id: o for o in (await db.execute(select(Order).options(selectinload(Order.lines)).where(Order.id.in_({t.order_id for t in tickets})))).scalars()}
    labels = dict((await db.execute(select(DiningTable.id, DiningTable.label).where(DiningTable.id.in_({o.table_id for o in orders.values() if o.table_id})))).all())
    people = dict((await db.execute(select(User.id, User.full_name_en).where(User.id.in_({t.assigned_to for t in tickets if t.assigned_to})))).all())
    sku_ids = {x.sku_id for o in orders.values() for x in o.lines}
    bars = dict((await db.execute(select(Sku.id, Sku.barcode).where(Sku.id.in_(sku_ids)))).all())
    out = []
    for t in tickets:
        o = orders[t.order_id]
        by_id = {x.id: x for x in o.lines}
        out.append({
            "id": str(t.id), "order_id": str(o.id), "order_no": o.public_no, "mode": o.mode, "table": labels.get(o.table_id), "state": t.state, "version": t.version,
            "due_at": t.due_at.isoformat() if t.due_at else None, "started_at": t.started_at.isoformat() if t.started_at else None, "operator": people.get(t.assigned_to),
            "operator_id": str(t.assigned_to) if t.assigned_to else None, "note": o.note, "exception": o.exception_state == "OPEN",
            "lines": [
                {"id": str(tl.id), "order_line_id": str(tl.order_line_id), "title_km": x.snapshot["title_km"], "title_en": x.snapshot["title_en"], "sku": x.snapshot["sku"], "barcode": bars.get(x.sku_id),
                 "attributes": x.snapshot["attributes"], "options": x.snapshot["options"], "qty": num(tl.assigned_qty), "checked": num(tl.checked_qty)}
                for tl in sorted(t.lines, key=lambda tl: by_id[tl.order_line_id].line_no) for x in (by_id[tl.order_line_id],)
            ],
        })
    return out


@router.get("/stations")
async def list_stations(outlet_id: uuid.UUID, user: CurrentUser = Depends(require_permission("kitchen", "view")), db: AsyncSession = Depends(get_db)):
    o = (await db.execute(select(Outlet).where(Outlet.id == outlet_id))).scalar_one_or_none()
    if o is None:
        raise not_found("Outlet")
    user.require(o.shop_id, o.id, "kitchen", "view", "Outlet")
    rows = (await db.execute(select(Station).where(Station.outlet_id == outlet_id, Station.active == True).order_by(Station.code))).scalars().all()  # noqa: E712
    load = dict((await db.execute(select(Ticket.station_id, func.count(Ticket.id)).where(Ticket.state.in_(("QUEUED", "WORKING")), Ticket.station_id.in_([s.id for s in rows])).group_by(Ticket.station_id))).all())
    return ok([{"id": str(s.id), "code": s.code, "name_km": s.name_km, "name_en": s.name_en, "kind": s.kind, "open": load.get(s.id, 0)} for s in rows])


async def _station(db: AsyncSession, user: CurrentUser, station_id: uuid.UUID, action: str) -> tuple[Station, uuid.UUID]:
    row = (await db.execute(select(Station, Outlet.shop_id).join(Outlet, Outlet.id == Station.outlet_id).where(Station.id == station_id))).first()
    if row is None:
        raise not_found("Station")
    user.require(row[1], row[0].outlet_id, "kitchen", action, "Station")
    return row[0], row[1]


@router.get("/stations/{station_id}/tickets")
async def station_tickets(station_id: uuid.UUID, user: CurrentUser = Depends(require_permission("kitchen", "view")), db: AsyncSession = Depends(get_db)):
    """API-026. Oldest promise first."""
    await _station(db, user, station_id, "view")
    rows = (
        await db.execute(select(Ticket).options(selectinload(Ticket.lines)).where(Ticket.station_id == station_id, Ticket.state.in_(("QUEUED", "WORKING"))).order_by(Ticket.due_at, Ticket.created_at).limit(200))
    ).scalars().all()
    return ok(await ticket_views(db, list(rows)))


async def _ticket(db: AsyncSession, user: CurrentUser, ticket_id: uuid.UUID) -> tuple[Ticket, Order, Station, uuid.UUID]:
    base = (await db.execute(select(Ticket.order_id, Ticket.station_id).where(Ticket.id == ticket_id))).first()
    if base is None:
        raise not_found("Ticket")
    station, shop_id = await _station(db, user, base.station_id, "process")
    order = await ordering.lock_order(db, base.order_id)
    return await lock(db, Ticket, ticket_id, "Ticket", (selectinload(Ticket.lines),)), order, station, shop_id


def _mine(t: Ticket, user: CurrentUser) -> None:
    if t.state != "WORKING":
        raise conflict("INVALID_STATUS_TRANSITION", "Start this ticket first" if t.state == "QUEUED" else "This ticket is already finished")
    if t.assigned_to != user.id:
        raise conflict("NOT_YOUR_TICKET", "Another operator is working on this ticket", "មានបុគ្គលិកផ្សេងកំពុងធ្វើការលើសំបុត្រនេះ")


@router.post("/tickets/{ticket_id}/claim")
async def claim_ticket(ticket_id: uuid.UUID, payload: VersionIn, request: Request, user: CurrentUser = Depends(require_permission("kitchen", "process")), db: AsyncSession = Depends(get_db)):
    """API-027. The first tap wins; a second tap is told who has it (FR-059). Recipe stock is used up now (FR-079)."""
    t, order, station, shop_id = await _ticket(db, user, ticket_id)
    if t.state == "WORKING":
        return ok({**(await ticket_views(db, [t]))[0], "claimed": t.assigned_to == user.id})
    check_version(t, payload.version)
    if t.state != "QUEUED" or order.fulfillment not in ("ACCEPTED", "PREPARING"):
        raise conflict("INVALID_STATUS_TRANSITION", "This ticket is already finished")
    if station.kind in ("KITCHEN", "BAR"):
        await stock.issue(db, order, [tl.order_line_id for tl in t.lines])
    t.state, t.assigned_to, t.started_at, t.version = "WORKING", user.id, clock.now(), t.version + 1
    if order.fulfillment == "ACCEPTED":
        await ordering.move(db, order, "PREPARING", user.ref)
    await audit(db, request, user, "CLAIM", "Ticket", t.id, shop_id)
    await db.commit()
    return ok({**(await ticket_views(db, [t]))[0], "claimed": True})


@router.post("/tickets/{ticket_id}/scan")
async def scan_item(ticket_id: uuid.UUID, payload: ScanIn, user: CurrentUser = Depends(require_permission("kitchen", "process")), db: AsyncSession = Depends(get_db)):
    """Check a pick by SKU code or barcode. Another size or colour is another SKU, so it never matches (FR-060)."""
    t, order, station, _ = await _ticket(db, user, ticket_id)
    _mine(t, user)
    by_id = {x.id: x for x in order.lines}
    skus = {s.id: s for s in (await db.execute(select(Sku).where(Sku.id.in_({by_id[tl.order_line_id].sku_id for tl in t.lines})))).scalars()}
    code = payload.code.strip().lower()
    hits = [tl for tl in t.lines if code in (skus[by_id[tl.order_line_id].sku_id].code.lower(), (skus[by_id[tl.order_line_id].sku_id].barcode or "").lower())]
    if not hits:
        raise conflict("WRONG_ITEM", "This item is not on the ticket", "ទំនិញនេះមិនមានក្នុងសំបុត្រទេ", {"scanned": payload.code})
    open_lines = [tl for tl in hits if tl.assigned_qty - tl.checked_qty >= payload.qty]
    if not open_lines:
        raise conflict("ALREADY_PICKED", "All of this item was already checked", "ទំនិញនេះបានពិនិត្យគ្រប់ចំនួនហើយ")
    tl = open_lines[0]
    tl.checked_qty += payload.qty
    if tl.checked_qty == tl.assigned_qty:
        await stock.issue(db, order, [tl.order_line_id])
    t.version += 1
    await db.commit()
    return ok((await ticket_views(db, [t]))[0])


@router.post("/tickets/{ticket_id}/complete")
async def complete_ticket(ticket_id: uuid.UUID, payload: CompleteIn, request: Request, user: CurrentUser = Depends(require_permission("kitchen", "process")), db: AsyncSession = Depends(get_db)):
    """API-028. Kitchen and bar tick each line; packing must have scanned it. The last station makes the order ready (FR-061)."""
    t, order, station, shop_id = await _ticket(db, user, ticket_id)
    _mine(t, user)
    check_version(t, payload.version)
    if station.kind in ("KITCHEN", "BAR"):
        for tl in t.lines:
            if tl.id in payload.checked_lines:
                tl.checked_qty = tl.assigned_qty
    missing = [str(tl.id) for tl in t.lines if tl.checked_qty != tl.assigned_qty]
    if missing:
        raise conflict("LINES_UNCHECKED", "Check every item first", "សូមពិនិត្យទំនិញទាំងអស់ជាមុនសិន", {"lines": missing})
    t.state, t.completed_at, t.version = "COMPLETE", clock.now(), t.version + 1
    await ordering.add_event(db, order, "STATION_DONE", user.ref, public=False, data={"station": station.code})
    ready = await ordering.maybe_ready(db, order, user.ref)
    await audit(db, request, user, "COMPLETE", "Ticket", t.id, shop_id)
    await db.commit()
    return ok({"id": str(t.id), "state": t.state, "order_ready": ready, "fulfillment": order.fulfillment})


# ------------------------------------------------------------------------------------------------ receipts
def receipt_view(r: Receipt, order: Order) -> Dict[str, Any]:
    return {"order_id": str(order.id), "order_no": order.public_no, "revision": r.revision, "copies": r.copies, "copy": r.copies > 1, "checksum": r.checksum, "content": r.content}


async def _receipt(db: AsyncSession, order: Order) -> Receipt:
    r = (await db.execute(select(Receipt).where(Receipt.order_id == order.id).order_by(Receipt.revision.desc()).limit(1))).scalar_one_or_none()
    if r is None:
        raise conflict("NO_RECEIPT", "The receipt appears once the payment is verified", "បង្កាន់ដៃនឹងមានបន្ទាប់ពីបានផ្ទៀងផ្ទាត់ការទូទាត់")
    return r


@router.get("/orders/{order_id}/receipt")
async def get_receipt(order_id: uuid.UUID, who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    """API-054. The grant expires and opens only for the person it was made for (FR-124)."""
    order = await find_order(db, who, order_id)
    r = await _receipt(db, order)
    ttl = get_settings().LINK_TTL
    return ok({**receipt_view(r, order), "grant": vault.sign_grant("receipt", str(order.id), who.ref, ttl), "expires_in": ttl})


@router.get("/receipts/{grant}")
async def open_receipt(grant: str, who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    g = vault.open_grant(grant, "receipt")
    if g is None or g["s"] not in (who.refs if isinstance(who, Buyer) else [who.ref]):
        raise not_found("Receipt")
    order = await find_order(db, who, uuid.UUID(g["r"]))
    return ok(receipt_view(await _receipt(db, order), order))


@router.post("/orders/{order_id}/receipt/print")
async def print_receipt(order_id: uuid.UUID, request: Request, user: CurrentUser = Depends(require_permission("orders", "view")), db: AsyncSession = Depends(get_db)):
    """Counts a paper copy. The second one onward is marked as a copy and changes no money or stock (FR-086)."""
    order = await find_order(db, user, order_id)
    r = await lock(db, Receipt, (await _receipt(db, order)).id, "Receipt")
    r.copies += 1
    await audit(db, request, user, "PRINT", "Receipt", r.id, order.shop_id, new={"copies": r.copies})
    await db.commit()
    return ok(receipt_view(r, order))


__all__ = ["TicketLine", "find_order", "full_view", "may_read", "router"]
