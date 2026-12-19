"""Shared steps for the acceptance tests: sign in, stock a fresh item, place an order."""
import uuid

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.merchant import DiningTable, Outlet, QrLink, Shop
from app.models.orders import Order, Station
from app.models.stock import Balance, Hold
from app.services import vault

API = "/api/v1"
PASSWORDS = {"admin": "Admin@2026!", "owner": "Owner@2026!", "cashier": "Cashier@2026!", "kitchen": "Kitchen@2026!", "finance": "Finance@2026!"}


def code(r) -> str:
    return r.json()["error"]["code"]


def good(r, status=None) -> dict:
    assert (r.status_code == status) if status else (r.status_code < 300), f"{r.status_code} {r.text}"
    return r.json()["data"]


def key() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


_signed_in: dict[str, dict] = {}


async def staff(client, username: str, password: str | None = None) -> dict:
    """One session per person and test run: the login limiter stays on, as in production."""
    if username not in _signed_in:
        r = await client.post(f"{API}/auth/login", json={"username": username, "password": password or PASSWORDS[username]})
        _signed_in[username] = {"Authorization": f"Bearer {good(r)['access_token']}"}
    return dict(_signed_in[username])


async def guest(client) -> dict:
    return {"X-Guest-Token": good(await client.post(f"{API}/auth/guest"))["guest_token"]}


async def one(stmt):
    async with AsyncSessionLocal() as db:
        return (await db.execute(stmt)).scalars().first()


async def outlet(code_: str = "PP01", slug: str = "chan-cafe") -> Outlet:
    return await one(select(Outlet).join(Shop, Shop.id == Outlet.shop_id).where(Shop.slug == slug, Outlet.code == code_))


async def table(label: str, outlet_code: str = "PP01") -> DiningTable:
    o = await outlet(outlet_code)
    return await one(select(DiningTable).where(DiningTable.outlet_id == o.id, DiningTable.label == label))


async def station(code_: str, outlet_code: str = "PP01") -> str:
    o = await outlet(outlet_code)
    return str((await one(select(Station).where(Station.outlet_id == o.id, Station.code == code_))).id)


async def qr_token(label: str | None, outlet_code: str = "PP01") -> str:
    o = await outlet(outlet_code)
    stmt = select(QrLink).where(QrLink.outlet_id == o.id, QrLink.revoked_at.is_(None))
    stmt = stmt.where(QrLink.table_id == (await table(label, outlet_code)).id) if label else stmt.where(QrLink.kind == "SHOP")
    return vault.decrypt((await one(stmt)).token_cipher)


async def balance(sku_id: str, outlet_code: str = "PP01") -> Balance:
    o = await outlet(outlet_code)
    return await one(select(Balance).where(Balance.outlet_id == o.id, Balance.sku_id == uuid.UUID(sku_id)))


async def holds(order_id: str) -> list[Hold]:
    async with AsyncSessionLocal() as db:
        return list((await db.execute(select(Hold).where(Hold.order_id == uuid.UUID(order_id)))).scalars())


async def order_row(order_id: str) -> Order:
    return await one(select(Order).where(Order.id == uuid.UUID(order_id)))


async def new_item(client, stock: int | None = 10, price: str = "4000", category: str = "Snacks", outlet_code: str = "PP01", tax: str = "ZERO", tracking: str = "STOCK", **sku) -> dict:
    """A fresh product with one SKU, its price and its stock. Returns product_id, sku_id and code."""
    h, o = await staff(client, "owner"), await outlet(outlet_code)
    c = sku.pop("code", "T" + uuid.uuid4().hex[:8].upper())
    p = good(await client.post(f"{API}/products", headers=h, json={"shop_id": str(o.shop_id), "title_km": f"ទំនិញ {c}", "title_en": f"Item {c}", "category": category, "skus": [{"code": c, "tracking": tracking, **sku}]}))
    rows = good(await client.get(f"{API}/products", headers=h, params={"outlet_id": str(o.id), "q": c}))
    s = rows[0]["skus"][0]
    good(await client.post(f"{API}/prices", headers=h, json={"outlet_id": str(o.id), "sku_id": s["id"], "amount": price, "tax_code": tax}))
    if stock:
        good(await receipt(client, h, s["id"], stock, outlet_code))
    return {"product_id": p["id"], "sku_id": s["id"], "code": c}


async def receipt(client, h: dict, sku_id: str, qty, outlet_code: str = "PP01", reason: str = "RECEIPT"):
    o = await outlet(outlet_code)
    return await client.post(f"{API}/inventory/movements", headers={**h, **key()}, json={"outlet_id": str(o.id), "sku_id": sku_id, "reason": reason, "quantity": str(qty), "evidence": "test note"})


async def cart(client, who: dict, items: list[tuple], outlet_code: str = "PP01", visit: str | None = None) -> dict:
    o = await outlet(outlet_code)
    c = good(await client.post(f"{API}/carts", headers=who, json={"outlet_id": str(o.id), "visit_id": visit}))
    for sku_id, qty, *options in items:
        c = good(await client.put(f"{API}/carts/{c['id']}/lines/new", headers=who, json={"sku_id": sku_id, "qty": qty, "options": options[0] if options else []}))
    return c


async def quote(client, who: dict, c: dict, mode: str = "PICKUP") -> dict:
    return good(await client.post(f"{API}/quotes", headers=who, json={"cart_id": c["id"], "version": c["version"], "mode": mode}))


async def checkout(client, who: dict, q: dict, tender: str = "COUNTER", headers: dict | None = None, **extra):
    body = {"quote_id": q["id"], "tender": tender, "accepted_total": q["due"], "table_id": q["table_id"], **extra}
    return await client.post(f"{API}/checkout", headers={**who, **(headers or key())}, json=body)


async def place(client, items: list[tuple], tender: str = "COUNTER", table_label: str | None = None, who: dict | None = None) -> tuple[dict, dict]:
    """Guest order from basket to commitment. Returns (buyer headers, checkout result)."""
    who = who or await guest(client)
    visit = good(await client.get(f"{API}/entry/{await qr_token(table_label)}", headers=who))["visit_id"] if table_label else None
    q = await quote(client, who, await cart(client, who, items, visit=visit), "TABLE" if table_label else "PICKUP")
    return who, good(await checkout(client, who, q, tender), 201)


async def act(client, who: dict, order_id: str, event: str, **body):
    v = (await order_row(order_id)).version
    return await client.post(f"{API}/orders/{order_id}/transitions", headers=who, json={"event": event, "version": v, **body})


async def khqr(client, who: dict, order_id: str) -> dict:
    return good(await client.post(f"{API}/orders/{order_id}/khqr", headers=who))


async def pay(client, who: dict, order_id: str, **body) -> dict:
    """Show the QR and let the sandbox bank pay it."""
    i = await khqr(client, who, order_id)
    good(await client.post(f"{API}/sandbox/payments/{i['id']}", headers=who, json=body))
    return i


async def terminal(client, outlet_code: str = "PP01") -> str:
    """A new terminal, so each test gets its own drawer."""
    o = await outlet(outlet_code)
    return good(await client.post(f"{API}/outlets/{o.id}/terminals", headers=await staff(client, "owner"), json={"device_ref": f"T-{uuid.uuid4().hex[:8]}"}))["id"]


async def open_drawer(client, who: dict, opening: str = "100000") -> dict:
    return good(await client.post(f"{API}/shifts", headers=who, json={"terminal_id": await terminal(client), "currency": "KHR", "opening": opening}))


async def sell(client, who: dict, shift: dict, items: list[tuple], total: str, tender: str = "CASH", received: str | None = None, headers: dict | None = None, **extra):
    lines = [{"sku_id": s, "qty": q, "options": o[0] if o else []} for s, q, *o in items]
    body = {"shift_id": shift["id"], "lines": lines, "tender": tender, "expected_total": total, "received": received if received or tender == "KHQR" else total, **extra}
    return await client.post(f"{API}/pos/sales", headers={**who, **(headers or key())}, json=body)


async def ticket(client, who: dict, station_code: str, order_id: str) -> dict | None:
    rows = good(await client.get(f"{API}/stations/{await station(station_code)}/tickets", headers=who))
    return next((t for t in rows if t["order_id"] == order_id), None)


async def claim(client, who: dict, t: dict):
    return await client.post(f"{API}/tickets/{t['id']}/claim", headers=who, json={"version": t["version"]})


async def work(client, who: dict, station_code: str, order_id: str) -> dict:
    """Claim the order's ticket at a station, check everything and complete it."""
    t = good(await claim(client, who, await ticket(client, who, station_code, order_id)))
    if station_code == "PACK":
        for x in t["lines"]:
            t = good(await client.post(f"{API}/tickets/{t['id']}/scan", headers=who, json={"code": x["sku"], "qty": x["qty"]}))
    return good(await client.post(f"{API}/tickets/{t['id']}/complete", headers=who, json={"version": t["version"], "checked_lines": [x["id"] for x in t["lines"]]}))


async def release(client, who: dict, order_id: str, mode: str = "PICKUP", **body):
    return await client.post(f"{API}/orders/{order_id}/release", headers=who, json={"mode": mode, **body})
