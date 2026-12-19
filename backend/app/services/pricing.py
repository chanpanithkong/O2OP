"""Server-side pricing: modifiers, effective prices, tax, and whether a SKU may be sold right now."""
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional, Sequence
import uuid
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import conflict, unprocessable
from app.models.auth import TaxCode
from app.models.catalog import Modifier, Price, Product, Sku
from app.models.merchant import Outlet
from app.services import clock, stock

STEP = {"KHR": Decimal("1"), "USD": Decimal("0.01")}
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def money(value: Decimal, currency: str) -> Decimal:
    """Whole riel or cents (SRS 6.1)."""
    return value.quantize(STEP[currency], rounding=ROUND_HALF_UP)


def show(value: Optional[Decimal], currency: str) -> Optional[str]:
    """Decimal string for JSON. Amounts never leave the server as floats."""
    return None if value is None else f"{money(value, currency):f}"


def num(value: Decimal) -> str:
    return f"{value.normalize():f}" if value else "0"


def valid_amount(value: Decimal, currency: str, what: str = "Amount") -> Decimal:
    if currency not in STEP:
        raise unprocessable("INVALID_CURRENCY", "Use KHR or USD")
    if value != money(value, currency):
        raise unprocessable("INVALID_INPUT", f"{what} must be whole riel for KHR or cents for USD")
    return value


def open_now(outlet: Outlet, now: datetime) -> bool:
    """Opening hours with the order cutoff. ["00:00","24:00"] means all day."""
    at = clock.local(now, outlet.timezone)
    span = (outlet.hours or {}).get(DAYS[at.weekday()])
    if not span:
        return False
    minute = at.hour * 60 + at.minute
    start, end = (int(x[:2]) * 60 + int(x[3:5]) for x in span)
    return start <= minute < end - outlet.cutoff_minutes


def assert_taking_orders(outlet: Outlet, now: datetime) -> None:
    if outlet.paused:
        raise conflict("OUTLET_PAUSED", "This branch has paused new orders", "សាខានេះផ្អាកទទួលការបញ្ជាទិញថ្មី", {"reason": outlet.pause_reason})
    if not open_now(outlet, now):
        raise conflict("OUTLET_CLOSED", "This branch is closed right now", "សាខានេះបិទហើយ")


def in_schedule(product: Product, outlet: Outlet, now: datetime) -> bool:
    if not product.available_from or not product.available_to:
        return True
    at = clock.local(now, outlet.timezone).strftime("%H:%M")
    return product.available_from <= at < product.available_to


def blocked_reason(product: Product, sku: Sku, outlet: Outlet, now: datetime) -> Optional[str]:
    """Why this SKU may not be shown or sold, ignoring stock and price."""
    if product.pharmacy_review in ("PENDING", "REFUSED"):
        return "RESTRICTED"
    if not sku.active or not sku.sellable or product.visibility in ("RETIRED", "DRAFT"):
        return "RETIRED"
    if product.visibility == "HIDDEN":
        return "HIDDEN"
    if not in_schedule(product, outlet, now):
        return "OUT_OF_SCHEDULE"
    return None


async def current_prices(db: AsyncSession, outlet_id: uuid.UUID, sku_ids: Sequence[uuid.UUID], currency: str, now: datetime, tier: str = "RETAIL") -> Dict[uuid.UUID, Price]:
    rows = await db.execute(
        select(Price).where(
            Price.outlet_id == outlet_id, Price.sku_id.in_(sku_ids), Price.currency == currency, Price.tier == tier,
            Price.starts_at <= now, or_(Price.ends_at.is_(None), Price.ends_at > now),
        )
    )
    return {p.sku_id: p for p in rows.scalars()}


def check_options(modifiers: Sequence[Modifier], options: Sequence[str], currency: str) -> tuple[Decimal, List[Dict[str, Any]]]:
    """Validate "group:choice" picks against the product (FR-020, FR-038). Returns the surcharge and readable names."""
    if len(set(options)) != len(options):
        raise unprocessable("INVALID_OPTION", "The same option was sent twice")
    picked: Dict[str, List[str]] = {}
    for ref in options:
        group, _, choice = ref.partition(":")
        picked.setdefault(group, []).append(choice)
    extra, names = Decimal(0), []
    for m in modifiers:
        codes = picked.pop(m.group_code, [])
        if not m.min_count <= len(codes) <= m.max_count:
            raise unprocessable("INVALID_OPTION", f"Choose {m.min_count} to {m.max_count} of {m.name_en or m.group_code}",
                                f"សូមជ្រើសរើស {m.min_count} ដល់ {m.max_count} នៃ {m.name_km or m.group_code}", [{"group": m.group_code}])
        by_code = {c["code"]: c for c in m.choices if c.get("active", True)}
        for code in codes:
            c = by_code.get(code)
            if c is None:
                raise unprocessable("INVALID_OPTION", f"Option {m.group_code}:{code} is not available", details=[{"group": m.group_code, "choice": code}])
            extra += Decimal(str((c.get("price") or {}).get(currency, "0")))
            names.append({"ref": f"{m.group_code}:{code}", "name_km": c.get("name_km") or code, "name_en": c.get("name_en") or code})
    if picked:
        raise unprocessable("INVALID_OPTION", f"Unknown option group {next(iter(picked))}")
    return extra, names


@dataclass
class Item:
    sku_id: uuid.UUID
    qty: Decimal
    options: List[str]
    key: str = ""  # caller's line id


async def price(db: AsyncSession, outlet: Outlet, items: Sequence[Item], currency: str, now: datetime, discount: Decimal = Decimal(0)) -> Dict[str, Any]:
    """Price a basket. Lines that cannot be sold come back with a `problem` instead of being dropped (FR-040)."""
    ids = list({i.sku_id for i in items})
    rows = (
        await db.execute(
            select(Sku).options(selectinload(Sku.product).selectinload(Product.modifiers)).where(Sku.id.in_(ids), Sku.shop_id == outlet.shop_id)
        )
    ).scalars().all()
    skus = {s.id: s for s in rows}
    graph = await stock.load_graph(db, list(skus))
    avail = await stock.availability(db, outlet.id, list(skus), graph)
    prices = await current_prices(db, outlet.id, ids, currency, now) if ids else {}
    taxes = {t.code: t for t in (await db.execute(select(TaxCode).where(TaxCode.is_active == True))).scalars()}  # noqa: E712

    lines: List[Dict[str, Any]] = []
    wanted: Dict[uuid.UUID, Decimal] = {}
    for i in items:
        s = skus.get(i.sku_id)
        if s is None:
            lines.append({"key": i.key, "sku_id": i.sku_id, "qty": i.qty, "problem": "NOT_FOUND"})
            continue
        p = prices.get(s.id)
        base: Dict[str, Any] = {
            "key": i.key, "sku_id": s.id, "sku": s.code, "qty": i.qty, "options": sorted(i.options), "title_km": s.product.title_km,
            "title_en": s.product.title_en, "category": s.product.category, "image_ref": s.product.image_ref, "attributes": s.attributes, "unit": s.unit,
        }
        problem = blocked_reason(s.product, s, outlet, now)
        if problem is None and p is None:
            problem = "NO_PRICE"
        extra, names = Decimal(0), []
        if problem is None:
            try:
                extra, names = check_options(s.product.modifiers, i.options, currency)
            except Exception:
                problem = "OPTION_CHANGED"
        a = avail[s.id]
        wanted[s.id] = wanted.get(s.id, Decimal(0)) + i.qty
        if problem is None and a.suspended:
            problem = "SUSPENDED"
        if problem is None and a.sold_out:
            problem = "SOLD_OUT"
        if problem is None and a.available is not None and a.available < wanted[s.id]:
            problem = "NOT_ENOUGH"
        demand = graph.demand(s.id, i.qty, i.options)
        if problem is None and demand is None:
            problem = "SOLD_OUT"
        unit = (p.amount if p else Decimal(0)) + extra
        base.update(
            problem=problem, option_names=names, unit_price=unit, gross=money(unit * i.qty, currency), price_version=p.version if p else None,
            tax_code=p.tax_code if p else "ZERO", available=a.available, demand=demand,
        )
        lines.append(base)

    good = [x for x in lines if not x.get("problem")]
    gross = sum((x["gross"] for x in good), Decimal(0))
    if discount > gross:
        raise unprocessable("INVALID_DISCOUNT", "The discount is larger than the goods")
    left, tax_total, total = discount, Decimal(0), Decimal(0)
    for n, x in enumerate(good):
        cut = left if n == len(good) - 1 else (money(discount * x["gross"] / gross, currency) if gross else Decimal(0))
        left -= cut
        t = taxes.get(x["tax_code"])
        rate = (t.rate_pct / 100) if t else Decimal(0)
        basis = x["gross"] - cut
        if t and t.is_inclusive:
            tax = money(basis - basis / (1 + rate), currency)
            x.update(tax_basis=basis - tax, net=basis)
        else:
            tax = money(basis * rate, currency)
            x.update(tax_basis=basis, net=basis + tax)
        x.update(discount=cut, tax=tax, tax_rate=rate, tax_inclusive=bool(t and t.is_inclusive))
        tax_total += tax
        total += x["net"]
    return {"lines": lines, "gross": gross, "discount": discount, "tax": tax_total, "total": total, "currency": currency,
            "problems": [{"key": x["key"], "sku": x.get("sku"), "reason": x["problem"]} for x in lines if x.get("problem")]}


def public_lines(priced: Dict[str, Any]) -> Dict[str, Any]:
    """Buyer-safe JSON: no component demand, no exact stock beyond what limits this basket."""
    cur = priced["currency"]
    out = []
    for x in priced["lines"]:
        out.append({
            "key": x["key"], "sku_id": str(x["sku_id"]), "sku": x.get("sku"), "qty": num(x["qty"]), "title_km": x.get("title_km"),
            "title_en": x.get("title_en"), "attributes": x.get("attributes") or {}, "options": x.get("option_names") or [],
            "image_ref": x.get("image_ref"), "unit_price": show(x.get("unit_price"), cur), "gross": show(x.get("gross"), cur),
            "problem": x.get("problem"),
        })
    return {"lines": out, "gross": show(priced["gross"], cur), "discount": show(priced["discount"], cur), "tax": show(priced["tax"], cur),
            "total": show(priced["total"], cur), "currency": cur, "problems": priced["problems"]}
