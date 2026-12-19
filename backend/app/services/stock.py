"""Shared inventory: recipe expansion, availability, holds, issues and the ordered stock feed (M13)."""
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import ROUND_FLOOR, Decimal
from typing import Dict, Iterable, List, Optional, Sequence
import uuid
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import conflict, unprocessable
from app.models.catalog import Component, Listing, Sku
from app.models.merchant import Outlet
from app.models.orders import Order, OrderLine
from app.models.stock import Balance, Hold, Movement, StockEvent
from app.services.tx import notify, write_lock

ZERO = Decimal(0)
Demand = Dict[uuid.UUID, Decimal]


@dataclass
class Graph:
    """Current component revisions for a set of SKUs and everything below them."""

    skus: Dict[uuid.UUID, Sku] = field(default_factory=dict)
    parts: Dict[uuid.UUID, List[Component]] = field(default_factory=dict)

    def demand(self, sku_id: uuid.UUID, qty: Decimal, options: Sequence[str] = ()) -> Optional[Demand]:
        """Base units needed, or None when a recipe has no usable component (it cannot be sold)."""
        sku = self.skus[sku_id]
        if sku.tracking == "NONE":
            return {}
        if sku.tracking == "STOCK":
            return {sku_id: qty}
        need: Demand = defaultdict(lambda: ZERO)
        used = [c for c in self.parts.get(sku_id, []) if c.option_ref is None or c.option_ref in options]
        if not used:
            return None
        for c in used:
            below = self.demand(c.component_sku_id, qty * c.factor)
            if below is None:
                return None
            for k, v in below.items():
                need[k] += v
        return dict(need)


async def load_graph(db: AsyncSession, sku_ids: Iterable[uuid.UUID]) -> Graph:
    g = Graph()
    frontier = set(sku_ids)
    while frontier:
        for s in (await db.execute(select(Sku).where(Sku.id.in_(frontier)))).scalars():
            g.skus[s.id] = s
        recipes = [i for i in frontier if i in g.skus and g.skus[i].tracking == "RECIPE"]
        frontier = set()
        if recipes:
            rows = (await db.execute(select(Component).where(Component.sku_id.in_(recipes)))).scalars().all()
            newest: Dict[uuid.UUID, int] = {}
            for c in rows:
                newest[c.sku_id] = max(newest.get(c.sku_id, 0), c.revision)
            for c in rows:
                if c.revision == newest[c.sku_id]:
                    g.parts.setdefault(c.sku_id, []).append(c)
                    if c.component_sku_id not in g.skus:
                        frontier.add(c.component_sku_id)
    return g


async def assert_no_cycle(db: AsyncSession, sku_id: uuid.UUID, component_ids: Iterable[uuid.UUID]) -> None:
    g = await load_graph(db, component_ids)
    if sku_id in g.skus:
        raise unprocessable("CIRCULAR_RECIPE", "A recipe cannot contain itself, directly or through another recipe")


@dataclass
class Availability:
    available: Optional[Decimal]  # None = not stock-limited
    suspended: bool
    low: bool
    hide_low: bool

    @property
    def sold_out(self) -> bool:
        return self.available is not None and self.available <= 0

    @property
    def visible(self) -> bool:
        return not (self.suspended or self.sold_out or (self.low and self.hide_low))


async def availability(db: AsyncSession, outlet_id: uuid.UUID, sku_ids: Sequence[uuid.UUID], graph: Optional[Graph] = None) -> Dict[uuid.UUID, Availability]:
    """Whole sellable units per SKU at an outlet. A recipe is limited by its scarcest fixed component."""
    if not sku_ids:
        return {}
    graph = graph or await load_graph(db, sku_ids)
    balances = {
        b.sku_id: b for b in (await db.execute(select(Balance).where(Balance.outlet_id == outlet_id, Balance.sku_id.in_(list(graph.skus))))).scalars()
    }
    listings = {
        x.sku_id: x for x in (await db.execute(select(Listing).where(Listing.outlet_id == outlet_id, Listing.sku_id.in_(sku_ids)))).scalars()
    }
    out: Dict[uuid.UUID, Availability] = {}
    for sid in sku_ids:
        options: list[str] = []
        need = graph.demand(sid, Decimal(1), options)
        if need is None and graph.parts.get(sid):  # every component depends on an option
            need = {}
        units: Optional[Decimal] = None
        low = False
        if need is None:
            units = ZERO
        else:
            for k, v in need.items():
                b = balances.get(k)
                atp = max(b.atp, ZERO) if b else ZERO
                n = (atp / v).to_integral_value(rounding=ROUND_FLOOR)
                units = n if units is None else min(units, n)
                low = low or (b is not None and b.low_at > 0 and atp <= b.low_at)
        item = listings.get(sid)
        out[sid] = Availability(units, bool(item and item.suspended), low, bool(item and item.hide_low))
    return out


async def lock_balances(db: AsyncSession, outlet_id: uuid.UUID, sku_ids: Iterable[uuid.UUID]) -> Dict[uuid.UUID, Balance]:
    """Lock in SKU order, always, so two baskets cannot deadlock or half-reserve (FR-078)."""
    await write_lock(db)
    rows = await db.execute(
        select(Balance)
        .where(Balance.outlet_id == outlet_id, Balance.sku_id.in_(sorted(sku_ids)))
        .order_by(Balance.sku_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return {b.sku_id: b for b in rows.scalars()}


async def publish(db: AsyncSession, outlet_id: uuid.UUID, changed: Dict[uuid.UUID, Decimal], balances: Dict[uuid.UUID, Balance]) -> None:
    """One event per changed balance, in the same commit (FR-084), plus the low-stock warning (FR-081).

    `changed` maps SKU to the ATP before the change.
    """
    if not changed:
        return
    ids = sorted(changed)
    last = (
        await db.execute(
            update(Outlet).where(Outlet.id == outlet_id).values(stock_cursor=Outlet.stock_cursor + len(ids)).returning(Outlet.stock_cursor)
            .execution_options(synchronize_session=False)
        )
    ).scalar_one()
    for n, sku_id in enumerate(ids, start=last - len(ids) + 1):
        b = balances[sku_id]
        b.seq += 1
        db.add(StockEvent(outlet_id=outlet_id, balance_id=b.id, sku_id=sku_id, seq=b.seq, cursor=n, available=max(b.atp, ZERO), visible=b.atp > 0))
        if b.low_at > 0 and changed[sku_id] > b.low_at >= b.atp:
            outlet = (await db.execute(select(Outlet).where(Outlet.id == outlet_id))).scalar_one()
            sku = (await db.execute(select(Sku).where(Sku.id == sku_id))).scalar_one()
            await notify(db, outlet.shop_id, outlet_id, ("MERCHANT_OWNER", "CASHIER"), f"Low stock: {sku.code}",
                         f"{max(b.atp, ZERO).normalize():f} left at {outlet.code}", "/inventory", "WARNING")
    await db.flush()


async def reserve(db: AsyncSession, order: Order, lines: Sequence[tuple[OrderLine, Demand]]) -> None:
    """All or nothing (FR-047). Raises STOCK_CHANGED with every short component."""
    total: Demand = defaultdict(lambda: ZERO)
    for _, need in lines:
        for k, v in need.items():
            total[k] += v
    if not total:
        return
    balances = await lock_balances(db, order.outlet_id, total)
    short = [k for k, v in total.items() if k not in balances or balances[k].atp < v]
    if short:
        codes = dict((await db.execute(select(Sku.id, Sku.code).where(Sku.id.in_(short)))).all())
        raise conflict(
            "STOCK_CHANGED", "Some items are no longer available in this quantity", "ទំនិញមួយចំនួនមិនមានគ្រប់ចំនួនទេ",
            [{"sku": codes[k], "sku_id": str(k), "requested": f"{total[k].normalize():f}",
              "available": f"{max(balances[k].atp, ZERO).normalize():f}" if k in balances else "0"} for k in short],
        )
    before = {k: balances[k].atp for k in total}
    for k, v in total.items():
        balances[k].held += v
    for line, need in lines:
        for k, v in sorted(need.items()):
            db.add(Hold(order_id=order.id, order_line_id=line.id, balance_id=balances[k].id, qty=v))
    await publish(db, order.outlet_id, before, balances)


async def _open_holds(db: AsyncSession, order: Order, line_ids: Optional[Sequence[uuid.UUID]]) -> tuple[list[Hold], Dict[uuid.UUID, Balance]]:
    stmt = select(Hold).where(Hold.order_id == order.id, Hold.state.in_(("HELD", "ALLOCATED")))
    if line_ids is not None:
        stmt = stmt.where(Hold.order_line_id.in_(line_ids))
    holds = list((await db.execute(stmt.with_for_update().execution_options(populate_existing=True))).scalars())
    skus = (await db.execute(select(Balance.sku_id).where(Balance.id.in_({h.balance_id for h in holds})))).scalars().all() if holds else []
    return holds, await lock_balances(db, order.outlet_id, skus) if holds else {}


async def release(db: AsyncSession, order: Order, line_ids: Optional[Sequence[uuid.UUID]] = None) -> int:
    """Free unconverted holds once (FR-080). The caller holds the order lock; a second call finds nothing."""
    holds, balances = await _open_holds(db, order, line_ids)
    by_id = {b.id: b for b in balances.values()}
    before = {k: b.atp for k, b in balances.items()}
    for h in holds:
        by_id[h.balance_id].held -= h.qty
        h.state = "RELEASED"
    await publish(db, order.outlet_id, before, balances)
    return len(holds)


async def allocate(db: AsyncSession, order: Order) -> None:
    """Paid or accepted: the stock no longer expires on the checkout timer (Appendix H)."""
    await db.execute(update(Hold).where(Hold.order_id == order.id, Hold.state == "HELD").values(state="ALLOCATED"))


async def issue(db: AsyncSession, order: Order, line_ids: Optional[Sequence[uuid.UUID]] = None) -> int:
    """Turn holds into a physical issue exactly once (FR-079)."""
    holds, balances = await _open_holds(db, order, line_ids)
    by_id = {b.id: b for b in balances.values()}
    before = {k: b.atp for k, b in balances.items()}
    for h in holds:
        b = by_id[h.balance_id]
        if b.on_hand < h.qty:
            raise conflict("STOCK_SHORT", "Counted stock is below what this order needs. Resolve the allocation case first.",
                           "ស្តុកជាក់ស្តែងមិនគ្រប់សម្រាប់ការបញ្ជាទិញនេះ")
        b.on_hand -= h.qty
        b.held -= h.qty
        h.state = "CONSUMED"
        db.add(Movement(balance_id=b.id, order_id=order.id, delta=-h.qty, on_hand_after=b.on_hand, reason="ISSUE", source_ref=f"hold:{h.id}"))
    await publish(db, order.outlet_id, before, balances)
    return len(holds)


async def adjust(db: AsyncSession, outlet_id: uuid.UUID, sku_id: uuid.UUID, delta: Decimal, reason: str, source_ref: str, evidence: str = "",
                 order_id: Optional[uuid.UUID] = None, reversed_id: Optional[uuid.UUID] = None, actor: Optional[uuid.UUID] = None) -> Balance:
    """Signed physical movement outside an order hold: receipt, count, shrinkage, return."""
    balances = await lock_balances(db, outlet_id, [sku_id])
    b = balances.get(sku_id)
    if b is None:
        raise unprocessable("NOT_TRACKED", "This SKU has no stock balance at the outlet")
    if b.on_hand + delta < 0:
        raise conflict("NEGATIVE_STOCK", "On-hand stock cannot go below zero", "ស្តុកមិនអាចតិចជាងសូន្យ")
    before = {sku_id: b.atp}
    b.on_hand += delta
    db.add(Movement(balance_id=b.id, order_id=order_id, delta=delta, on_hand_after=b.on_hand, reason=reason, source_ref=source_ref,
                    evidence=evidence, reversed_id=reversed_id, created_by=actor))
    await publish(db, outlet_id, before, balances)
    return b


async def ensure_balance(db: AsyncSession, outlet_id: uuid.UUID, sku_id: uuid.UUID) -> Balance:
    b = (await db.execute(select(Balance).where(Balance.outlet_id == outlet_id, Balance.sku_id == sku_id))).scalar_one_or_none()
    if b is None:
        b = Balance(outlet_id=outlet_id, sku_id=sku_id, on_hand=ZERO, held=ZERO, blocked=ZERO, buffer=ZERO, low_at=ZERO, seq=0)
        db.add(b)
        await db.flush()
    return b
