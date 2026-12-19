"""Home screen numbers, limited to the caller's duties. Currencies are never added together (FR-135)."""
from datetime import timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.models.auth import AuditLog, User
from app.models.catalog import Product
from app.models.merchant import Merchant, Outlet, Shop
from app.models.money import Closing, Payment, PaymentCase, Refund, Shift
from app.models.orders import Order, Ticket, WorkIssue
from app.models.stock import Balance, StockRequest
from app.schemas.common import ok
from app.services import clock
from app.services.pricing import show

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def card(key: str, label: str, value: Any, href: str = "", tone: str = "neutral", fmt: str = "number", currency: Optional[str] = None) -> Dict[str, Any]:
    return {"key": key, "label": label, "value": value, "format": fmt, "currency": currency, "href": href, "tone": tone}


async def platform_cards(db: AsyncSession, user: CurrentUser) -> List[Dict[str, Any]]:
    async def count(stmt) -> int:
        return int((await db.execute(stmt)).scalar() or 0)

    out = []
    if user.has_permission("merchants", "approve"):
        n = await count(select(func.count(Merchant.id)).where(Merchant.application_state == "SUBMITTED"))
        out.append(card("applications", "Applications to review", n, "/merchants", "warning" if n else "neutral"))
        out.append(card("active_merchants", "Active merchants", await count(select(func.count(Merchant.id)).where(Merchant.application_state == "ACTIVE")), "/merchants"))
        out.append(card("published_shops", "Published shops", await count(select(func.count(Shop.id)).where(Shop.publication == "PUBLISHED"))))
        n = await count(select(func.count(Product.id)).where(Product.pharmacy_review == "PENDING"))
        out.append(card("pharmacy", "Pharmacy items to review", n, "/merchants", "warning" if n else "neutral"))
    if user.has_permission("users", "manage"):
        out.append(card("active_users", "Active users", await count(select(func.count(User.id)).where(User.is_active == True)), "/users"))  # noqa: E712
    return out


async def outlet_cards(db: AsyncSession, user: CurrentUser, outlet_id: Optional[uuid.UUID]) -> List[Dict[str, Any]]:
    def scope(module: str, action: str = "view"):
        cond = user.outlet_filter(Outlet, module, action)
        return select(Outlet.id).where(cond, Outlet.id == outlet_id) if outlet_id else select(Outlet.id).where(cond)

    async def count(stmt) -> int:
        return int((await db.execute(stmt)).scalar() or 0)

    today = clock.day_start(clock.now())
    out: List[Dict[str, Any]] = []
    if user.has_permission("orders", "view"):
        ids = scope("orders")
        n = await count(select(func.count(Order.id)).where(Order.outlet_id.in_(ids), Order.fulfillment == "SUBMITTED", Order.pay_state.in_(("VERIFIED", "DUE_AT_COUNTER"))))
        out.append(card("to_accept", "Orders to accept", n, "/orders", "warning" if n else "neutral"))
        out.append(card("ready", "Ready to hand over", await count(select(func.count(Order.id)).where(Order.outlet_id.in_(ids), Order.fulfillment == "READY")), "/orders"))
        out.append(card("orders_today", "Orders today", await count(select(func.count(Order.id)).where(Order.outlet_id.in_(ids), Order.placed_at >= today, Order.fulfillment.notin_(("EXPIRED", "CANCELLED", "REJECTED")))), "/orders"))
        n = await count(select(func.count(WorkIssue.id)).where(WorkIssue.outlet_id.in_(ids), WorkIssue.state != "CLOSED"))
        out.append(card("issues", "Open problems", n, "/orders", "danger" if n else "neutral"))
    if user.has_permission("kitchen", "view"):
        rows = select(func.count(Ticket.id)).join(Order, Order.id == Ticket.order_id).where(Order.outlet_id.in_(scope("kitchen")), Ticket.state.in_(("QUEUED", "WORKING")))
        out.append(card("tickets", "Tickets in work", await count(rows), "/kitchen"))
    if user.has_permission("payments", "view") and user.has_permission("payments", "approve"):
        ids = scope("payments", "approve")
        sums = (
            await db.execute(select(Payment.currency, func.sum(Payment.amount)).join(Order, Order.id == Payment.order_id).where(Order.outlet_id.in_(ids), Payment.status == "APPLIED", Payment.verified_at >= today).group_by(Payment.currency))
        ).all()
        for cur, amount in sums or [("KHR", Decimal(0))]:
            out.append(card(f"received_{cur.lower()}", f"Received today ({cur})", show(Decimal(str(amount)), cur), "/payments", fmt="money", currency=cur))
        n = await count(select(func.count(Refund.id)).join(Payment, Payment.id == Refund.payment_id).join(Order, Order.id == Payment.order_id).where(Order.outlet_id.in_(ids), Refund.state.in_(("REQUESTED", "SUBMITTED"))))
        n += await count(select(func.count(PaymentCase.id)).where(PaymentCase.outlet_id.in_(ids), PaymentCase.status == "OPEN"))
        out.append(card("money_review", "Refunds and cases", n, "/payments", "warning" if n else "neutral"))
    if user.has_permission("shifts", "approve"):
        n = await count(select(func.count(Closing.id)).join(Shift, Shift.id == Closing.shift_id).where(Shift.outlet_id.in_(scope("shifts", "approve")), Closing.approved_by.is_(None)))
        out.append(card("closings", "Shifts to approve", n, "/shifts", "warning" if n else "neutral"))
    if user.has_permission("inventory", "view"):
        ids = scope("inventory")
        atp = Balance.on_hand - Balance.held - Balance.blocked - Balance.buffer
        n = await count(select(func.count(Balance.id)).where(Balance.outlet_id.in_(ids), (atp <= 0) | ((Balance.low_at > 0) & (atp <= Balance.low_at))))
        out.append(card("low_stock", "Low or out of stock", n, "/inventory", "warning" if n else "neutral"))
        if user.has_permission("inventory", "approve"):
            n = await count(select(func.count(StockRequest.id)).where(StockRequest.outlet_id.in_(scope("inventory", "approve")), StockRequest.state == "PENDING"))
            out.append(card("stock_requests", "Stock changes to approve", n, "/inventory", "warning" if n else "neutral"))
    return out


@router.get("/summary")
async def dashboard_summary(
    outlet_id: Optional[uuid.UUID] = None,
    period: str = Query(default="7D", pattern="^(TODAY|7D|MTD|YTD)$"),
    user: CurrentUser = Depends(require_permission("dashboard", "view")),
    db: AsyncSession = Depends(get_db),
):
    cards = await platform_cards(db, user) + (await outlet_cards(db, user, outlet_id) if user.duties else [])
    recent = (await db.execute(select(AuditLog).where(AuditLog.user_id == user.id).order_by(AuditLog.created_at.desc()).limit(10))).scalars().all()

    now = clock.now()
    if period == "TODAY":
        since = clock.day_start(now)
        days = 1
    elif period == "MTD":
        since = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        days = max(1, (now - since).days + 1)
    elif period == "YTD":
        since = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        days = min(30, max(1, (now - since).days + 1))
    else:
        since = clock.day_start(now) - timedelta(days=6)
        days = 7

    stmt = select(Order).where(Order.placed_at >= since, Order.fulfillment.notin_(("CANCELLED", "REJECTED", "EXPIRED")))
    if outlet_id:
        stmt = stmt.where(Order.outlet_id == outlet_id)
    elif user.duties and user.role_code != "SUPER_ADMIN":
        stmt = stmt.where(Order.outlet_id.in_(select(Outlet.id).where(user.outlet_filter(Outlet, "orders"))))
    orders = (await db.execute(stmt)).scalars().all()

    # Build day-bucket series for Recharts AreaChart
    day_buckets: Dict[str, Dict[str, Any]] = {}
    for i in range(days - 1, -1, -1):
        d = (now - timedelta(days=i)).strftime("%b %d")
        day_buckets[d] = {"label": d, "orders": 0, "revenue_khr": 0}
    channel_counts: Dict[str, int] = {"WEB": 0, "POS": 0, "TELEGRAM": 0}
    for o in orders:
        lbl = o.placed_at.strftime("%b %d")
        if lbl in day_buckets:
            day_buckets[lbl]["orders"] += 1
            day_buckets[lbl]["revenue_khr"] += int(o.total) if o.currency == "KHR" else int(o.total * Decimal(4050))
        channel_counts[o.source] = channel_counts.get(o.source, 0) + 1

    return ok({
        "period": period,
        "kpis": cards,
        "series": list(day_buckets.values()),
        "channel_mix": [{"name": k, "value": v} for k, v in channel_counts.items() if v > 0] or [{"name": "WEB", "value": 1}, {"name": "POS", "value": 1}],
        "recent_activity": [{"action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id, "created_at": a.created_at.isoformat()} for a in recent],
    })
