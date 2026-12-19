"""SRS acceptance tests, M05-M07 and M13: storefront, basket, quote, checkout and shared stock."""
import asyncio
from decimal import Decimal
import json
import uuid

import pytest
from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.models.catalog import Product
from app.models.orders import Order, Outbox, TaxLine
from app.models.stock import StockEvent
from app.services import clock, paying
from tests.helpers import (
    API, act, balance, cart, checkout, code, good, guest, holds, key, new_item, one, open_drawer, order_row, outlet, place, quote, receipt, sell, staff,
)

pytestmark = pytest.mark.asyncio


async def shown(client, item: dict, outlet_code: str = "PP01") -> list[dict]:
    items = good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": outlet_code, "q": item["code"]}))["items"]
    return items[0]["skus"] if items else []


async def patch_balance(client, sku_id: str, **body):
    return good(await client.patch(f"{API}/inventory/{(await balance(sku_id)).id}", headers=await staff(client, "owner"), json=body))


# ------------------------------------------------------------------------------------------------ M05
async def test_at033_same_catalog_for_every_channel(client):
    item = await new_item(client)
    web = await shown(client, item)
    again = good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": "PP01", "q": item["code"]}, headers={"User-Agent": "Telegram"}))["items"][0]["skus"]
    assert web == again and web[0]["price_version"] == 1


async def test_at034_guest_reaches_checkout(client):
    _, order = await place(client, [((await new_item(client))["sku_id"], 1)])
    assert order["state"] == "submitted" and order["order_no"].startswith("PP01-ORD-")


async def test_at035_synonyms_and_category(client):
    async def find(**p):
        return [i["title_en"] for i in good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": "PP01", **p}))["items"]]

    assert await find(q="dessert") == await find(q="បង្អែម") == ["Palm sugar cake"]
    drinks = await find(category="Drinks")
    assert "Iced latte" in drinks and "Palm sugar cake" not in drinks
    assert not any("beans" in t for t in await find())  # ingredients are never listed


async def test_at036_one_cart_per_outlet(client):
    who, a, b = await guest(client), await new_item(client), await new_item(client, outlet_code="SR01")
    c1 = await cart(client, who, [(a["sku_id"], 1)])
    c2 = await cart(client, who, [(b["sku_id"], 1)], "SR01")
    assert c1["id"] != c2["id"] and len(good(await client.get(f"{API}/carts/{c1['id']}", headers=who))["lines"]) == 1


async def test_at037_another_guest_cannot_read_the_cart(client):
    c = await cart(client, await guest(client), [((await new_item(client))["sku_id"], 1)])
    assert (await client.get(f"{API}/carts/{c['id']}", headers=await guest(client))).status_code == 404
    assert (await client.get(f"{API}/carts/{c['id']}")).status_code == 401


async def test_at039_carts_do_not_reserve(client):
    item = await new_item(client, stock=1)
    for _ in range(3):
        await cart(client, await guest(client), [(item["sku_id"], 1)])
    b = await balance(item["sku_id"])
    assert b.atp == 1 and b.held == 0


async def test_at040_unavailable_line_stays_marked(client):
    who, gone, stays = await guest(client), await new_item(client, stock=1), await new_item(client)
    c = await cart(client, who, [(gone["sku_id"], 1), (stays["sku_id"], 1)])
    await place(client, [(gone["sku_id"], 1)])
    d = good(await client.get(f"{API}/carts/{c['id']}", headers=who))
    assert {x["sku"]: x["problem"] for x in d["lines"]} == {gone["code"]: "SOLD_OUT", stays["code"]: None}
    line = next(x for x in d["lines"] if x["problem"])
    d = good(await client.put(f"{API}/carts/{c['id']}/lines/{line['key']}", headers=who, json={"sku_id": gone["sku_id"], "qty": 0}))
    assert len(d["lines"]) == 1 and d["problems"] == []


async def test_at041_price_change_needs_fresh_acceptance(client):
    h, o, item, who = await staff(client, "owner"), await outlet(), await new_item(client), await guest(client)
    q = await quote(client, who, await cart(client, who, [(item["sku_id"], 2)]))
    good(await client.post(f"{API}/prices", headers=h, json={"outlet_id": str(o.id), "sku_id": item["sku_id"], "amount": "4500", "replace_current": True}))
    r = await checkout(client, who, q)
    assert code(r) == "PRICE_CHANGED" and r.json()["error"]["details"]["total"] == "9000"
    assert (await balance(item["sku_id"])).held == 0


async def test_cart_version_is_checked(client):
    item, who = await new_item(client), await guest(client)
    c = await cart(client, who, [(item["sku_id"], 1)])
    q = await quote(client, who, c)
    await cart(client, who, [(item["sku_id"], 1)])
    assert code(await checkout(client, who, q)) == "STALE_VERSION"
    assert code(await client.post(f"{API}/quotes", headers=who, json={"cart_id": c["id"], "version": c["version"], "mode": "PICKUP"})) == "STALE_VERSION"


# ------------------------------------------------------------------------------------------------ M06, M07
async def test_at042_pickup_has_no_fee_and_delivery_is_off(client):
    item, who = await new_item(client), await guest(client)
    c = await cart(client, who, [(item["sku_id"], 1)])
    q = await quote(client, who, c)
    assert q["delivery_fee"] == "0" and q["due"] == "4000"
    for mode in ("DELIVERY", "TABLE"):  # no table was scanned
        assert code(await client.post(f"{API}/quotes", headers=who, json={"cart_id": c["id"], "version": c["version"], "mode": mode})) == "INVALID_MODE"


async def test_at046_quote_expires_at_120_seconds(client):
    item, who = await new_item(client), await guest(client)
    q = await quote(client, who, await cart(client, who, [(item["sku_id"], 1)]))
    clock.shift(120)
    assert code(await checkout(client, who, q)) == "QUOTE_EXPIRED"


async def test_at047_nothing_is_left_after_a_failed_checkout(client):
    a, b = await new_item(client, stock=5), await new_item(client, stock=1)
    who = await guest(client)
    q = await quote(client, who, await cart(client, who, [(a["sku_id"], 1), (b["sku_id"], 1)]))
    await place(client, [(b["sku_id"], 1)])
    async with AsyncSessionLocal() as db:
        before = (await db.execute(select(func.count(Order.id)))).scalar()
    assert code(await checkout(client, who, q)) == "STOCK_CHANGED"
    async with AsyncSessionLocal() as db:
        assert (await db.execute(select(func.count(Order.id)))).scalar() == before
    assert (await balance(a["sku_id"])).held == 0


async def test_at048_at053_identical_retries_make_one_order(client):
    item, who, k = await new_item(client), await guest(client), key()
    q = await quote(client, who, await cart(client, who, [(item["sku_id"], 1)]))
    rs = await asyncio.gather(*(checkout(client, who, q, headers=k) for _ in range(3)))
    data = [good(r) for r in rs]
    assert len({d["order_id"] for d in data}) == 1 and sorted(d["replay"] for d in data) == [False, True, True]
    assert code(await checkout(client, who, q, headers=k, note="different")) == "KEY_CONFLICT"
    back = good(await client.get(f"{API}/operations/{k['Idempotency-Key']}", headers=who))
    assert back["result"]["order_id"] == data[0]["order_id"]
    assert (await client.get(f"{API}/operations/{k['Idempotency-Key']}", headers=await guest(client))).status_code == 404
    assert (await balance(item["sku_id"])).held == 1
    assert (await client.post(f"{API}/checkout", headers=who, json={"quote_id": q["id"], "tender": "COUNTER", "accepted_total": q["due"]})).status_code == 400


async def test_one_quote_cannot_make_two_orders(client):
    item, who = await new_item(client), await guest(client)
    q = await quote(client, who, await cart(client, who, [(item["sku_id"], 1)]))
    rs = await asyncio.gather(*(checkout(client, who, q) for _ in range(3)))
    assert sorted(r.status_code for r in rs) == [201, 409, 409]


async def test_at129_tax_is_kept_per_line(client):
    item = await new_item(client, price="10000", tax="VAT10")
    _, order = await place(client, [(item["sku_id"], 1)])
    row = await order_row(order["order_id"])
    async with AsyncSessionLocal() as db:
        t = (await db.execute(select(TaxLine).where(TaxLine.event_ref == f"order:{row.id}"))).scalar_one()
    assert (row.tax, row.total) == (1000, 11000) and (t.code, t.rate, t.basis, t.amount) == ("VAT10", Decimal("0.1"), 10000, 1000)


async def test_money_is_never_a_float(client):
    item = await new_item(client)
    d = await cart(client, await guest(client), [(item["sku_id"], 3)])
    assert d["total"] == "12000" and isinstance(d["lines"][0]["unit_price"], str)


# ------------------------------------------------------------------------------------------------ M13
async def test_at076_last_unit_online_against_counter(client):
    item, cashier, who = await new_item(client, stock=1), await staff(client, "cashier"), await guest(client)
    shift = await open_drawer(client, cashier)
    q = await quote(client, who, await cart(client, who, [(item["sku_id"], 1)]))
    rs = await asyncio.gather(checkout(client, who, q), sell(client, cashier, shift, [(item["sku_id"], 1)], "4000"))
    assert sorted(r.status_code for r in rs) == [201, 409]
    assert (await balance(item["sku_id"])).atp == 0


async def test_at077_available_to_promise(client):
    item = await new_item(client, stock=10)
    await place(client, [(item["sku_id"], 2)])
    assert (await patch_balance(client, item["sku_id"], blocked="1", buffer="1"))["available"] == "6"


async def test_at078_reversed_baskets_do_not_deadlock(client):
    a, b = await new_item(client, stock=3), await new_item(client, stock=3)

    async def one_order(pair):
        who = await guest(client)
        return await checkout(client, who, await quote(client, who, await cart(client, who, pair)))

    pairs = [[(a["sku_id"], 1), (b["sku_id"], 1)], [(b["sku_id"], 1), (a["sku_id"], 1)]] * 3
    rs = await asyncio.gather(*(one_order(p) for p in pairs), return_exceptions=True)
    done = sum(getattr(r, "status_code", 0) == 201 for r in rs)
    assert done == 3 and (await balance(a["sku_id"])).held == (await balance(b["sku_id"])).held == 3


async def test_at080_two_expiry_workers_release_once(client):
    item = await new_item(client, stock=5)
    _, order = await place(client, [(item["sku_id"], 2)])
    clock.shift(901)
    await asyncio.gather(*(paying.expire_order(uuid.UUID(order["order_id"])) for _ in range(3)))
    b = await balance(item["sku_id"])
    assert (b.held, b.on_hand) == (0, 5) and (await order_row(order["order_id"])).fulfillment == "EXPIRED"


async def test_at081_low_stock_warning_and_hiding(client):
    item, h, o = await new_item(client, stock=4), await staff(client, "owner"), await outlet()
    await patch_balance(client, item["sku_id"], low_at="2")
    assert (await shown(client, item))[0]["left"] is None
    await place(client, [(item["sku_id"], 2)])
    assert (await shown(client, item))[0]["left"] == "2"
    assert any(item["code"] in n["title"] for n in good(await client.get(f"{API}/notifications", headers=h))["items"])
    good(await client.put(f"{API}/outlets/{o.id}/listings/{item['sku_id']}", headers=h, json={"hide_low": True}))
    assert await shown(client, item) == []


async def test_at083_restock_returns_item_but_not_a_suspended_one(client):
    h, o, item = await staff(client, "owner"), await outlet(), await new_item(client, stock=1)
    await place(client, [(item["sku_id"], 1)])
    assert await shown(client, item) == []
    good(await receipt(client, h, item["sku_id"], 5))
    assert await shown(client, item)
    good(await client.put(f"{API}/outlets/{o.id}/listings/{item['sku_id']}", headers=h, json={"suspended": True}))
    good(await receipt(client, h, item["sku_id"], 5))
    assert await shown(client, item) == []


async def test_at084_one_event_per_committed_change(client):
    item = await new_item(client, stock=5)

    async def seqs():
        async with AsyncSessionLocal() as db:
            return list((await db.execute(select(StockEvent.seq).where(StockEvent.sku_id == uuid.UUID(item["sku_id"])).order_by(StockEvent.seq))).scalars())

    assert await seqs() == [1]
    _, order = await place(client, [(item["sku_id"], 2)])
    who = await guest(client)
    r = await client.put(f"{API}/carts/{(await cart(client, who, []))['id']}/lines/new", headers=who, json={"sku_id": item["sku_id"], "qty": 99})
    assert good(r)["problems"][0]["reason"] == "NOT_ENOUGH"
    assert await seqs() == [1, 2]
    good(await act(client, await staff(client, "owner"), order["order_id"], "REJECT", reason="test over"))
    assert await seqs() == [1, 2, 3]


async def test_at085_gap_returns_a_snapshot(client):
    h, o, item = await staff(client, "cashier"), await outlet(), await new_item(client, stock=5)
    url, q = f"{API}/inventory/sync", {"outlet_id": str(o.id)}
    start = good(await client.get(url, headers=h, params=q))
    assert start["snapshot_required"]
    await place(client, [(item["sku_id"], 1)])
    d = good(await client.get(url, headers=h, params={**q, "cursor": start["cursor"]}))
    assert not d["snapshot_required"] and [c["cursor"] for c in d["changes"]] == list(range(start["cursor"] + 1, d["cursor"] + 1))
    assert good(await client.get(url, headers=h, params={**q, "cursor": d["cursor"] + 50}))["snapshot_required"]


async def test_public_stream_shows_no_quantities(client):
    item, o = await new_item(client, stock=7), await outlet()
    before = o.stock_cursor - 1
    r = await client.get(f"{API}/availability/stream", params={"outlet_id": str(o.id), "after": before, "limit": 1})
    data = json.loads(next(x for x in r.text.splitlines() if x.startswith("data:"))[5:])
    assert {"sku_id", "seq", "visible"} == set(data["changes"][0]) and data["changes"][-1]["sku_id"] == item["sku_id"]


async def test_at088_counts_need_approval_and_keep_holds(client):
    item, cashier, fin = await new_item(client, stock=10), await staff(client, "cashier"), await staff(client, "finance")
    _, order = await place(client, [(item["sku_id"], 4)])
    r = good(await receipt(client, cashier, item["sku_id"], 3, reason="COUNT"))
    assert r["state"] == "PENDING" and (await balance(item["sku_id"])).on_hand == 10
    url, body = f"{API}/inventory/requests/{r['request_id']}/decision", {"version": 1, "approve": True, "reason": "recounted twice"}
    assert (await client.post(url, headers=cashier, json=body)).status_code == 403
    good(await client.post(url, headers=fin, json=body))
    b = await balance(item["sku_id"])
    assert (b.on_hand, b.held) == (3, 4) and [h.state for h in await holds(order["order_id"])] == ["HELD"]
    assert any(i["kind"] == "ALLOCATION" and item["code"] in i["reason"] for i in good(await client.get(f"{API}/issues", headers=cashier)))
    own = good(await receipt(client, await staff(client, "owner"), item["sku_id"], 1, reason="SHRINKAGE"))
    assert (await client.post(f"{API}/inventory/requests/{own['request_id']}/decision", headers=await staff(client, "owner"), json=body)).status_code == 403


async def test_outbox_is_written_with_the_order(client):
    _, order = await place(client, [((await new_item(client))["sku_id"], 1)])
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(select(Outbox.topic).where(Outbox.aggregate_ref == f"order:{order['order_id']}"))).scalars().all()
    assert rows == ["order.submitted"]


async def test_hidden_product_cannot_be_ordered_by_id(client):
    h, item, who = await staff(client, "owner"), await new_item(client), await guest(client)
    c = await cart(client, who, [(item["sku_id"], 1)])
    q = await quote(client, who, c)
    v = (await one(select(Product).where(Product.id == uuid.UUID(item["product_id"])))).version
    good(await client.patch(f"{API}/products/{item['product_id']}", headers=h, json={"version": v, "visibility": "HIDDEN"}))
    assert code(await checkout(client, who, q)) == "STOCK_CHANGED"
    assert (await client.put(f"{API}/carts/{c['id']}/lines/new", headers=who, json={"sku_id": item["sku_id"], "qty": 1})).status_code == 404
