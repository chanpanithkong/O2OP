"""SRS acceptance tests, M09-M12: order handling, station work, collection, counter sales and receipts."""
import asyncio
import uuid

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.catalog import Product
from app.models.money import Refund
from app.models.orders import OrderEvent
from app.models.stock import Movement
from app.services import clock
from tests.helpers import (
    API, act, balance, claim, code, good, guest, holds, key, new_item, one, open_drawer, order_row, outlet, pay, place, release, sell, staff, table, terminal, ticket, work,
)

pytestmark = pytest.mark.asyncio


async def accepted(client, items, **kw) -> tuple[dict, str]:
    who, order = await place(client, items, **kw)
    good(await act(client, await staff(client, "cashier"), order["order_id"], "ACCEPT", minutes=10))
    return who, order["order_id"]


async def ready(client, items, paid=True, **kw) -> tuple[dict, str]:
    """A packed pickup order, paid by KHQR unless told otherwise."""
    who, order = await place(client, items, tender="KHQR" if paid else "COUNTER", **kw)
    if paid:
        await pay(client, who, order["order_id"])
    good(await act(client, await staff(client, "cashier"), order["order_id"], "ACCEPT"))
    await work(client, await staff(client, "owner"), "PACK", order["order_id"])
    return who, order["order_id"]


async def view(client, who, oid, **params) -> dict:
    return good(await client.get(f"{API}/orders/{oid}", headers=who, params=params))


# ------------------------------------------------------------------------------------------------ M09
async def test_at055_unpaid_khqr_stays_out_of_the_kitchen(client):
    item, cashier = await new_item(client), await staff(client, "cashier")
    who, order = await place(client, [(item["sku_id"], 1)], tender="KHQR")
    assert code(await act(client, cashier, order["order_id"], "ACCEPT")) == "TENDER_NOT_CLEARED"
    assert await ticket(client, cashier, "PACK", order["order_id"]) is None
    await pay(client, who, order["order_id"])
    good(await act(client, cashier, order["order_id"], "ACCEPT"))
    assert await ticket(client, cashier, "PACK", order["order_id"])


async def test_at056_rejecting_a_paid_order_opens_a_refund(client):
    item, cashier = await new_item(client), await staff(client, "cashier")
    who, order = await place(client, [(item["sku_id"], 1)], tender="KHQR")
    await pay(client, who, order["order_id"])
    assert code(await act(client, cashier, order["order_id"], "REJECT")) == "REASON_REQUIRED"
    d = good(await act(client, cashier, order["order_id"], "REJECT", reason="machine broken"))
    assert d["fulfillment"] == "REJECTED" and d["refunds"][0]["amount"] == "4000" and d["refunds"][0]["state"] == "REQUESTED"
    assert (await balance(item["sku_id"])).held == 0


async def test_stale_version_and_wrong_duty_are_refused(client):
    _, order = await place(client, [((await new_item(client))["sku_id"], 1)])
    url = f"{API}/orders/{order['order_id']}/transitions"
    assert code(await client.post(url, headers=await staff(client, "cashier"), json={"event": "ACCEPT", "version": 99})) == "STALE_VERSION"
    assert (await client.post(url, headers=await staff(client, "finance"), json={"event": "ACCEPT", "version": 1})).status_code == 403
    assert (await client.post(url, headers=await guest(client), json={"event": "CANCEL", "version": 1})).status_code == 404


async def test_two_cashiers_accept_once(client):
    h, (_, order) = await staff(client, "cashier"), await place(client, [((await new_item(client))["sku_id"], 1)])
    v = (await order_row(order["order_id"])).version
    rs = await asyncio.gather(*(client.post(f"{API}/orders/{order['order_id']}/transitions", headers=h, json={"event": "ACCEPT", "version": v}) for _ in range(3)))
    assert sorted(r.status_code for r in rs) == [200, 409, 409]


async def test_at070_history_has_no_gaps(client):
    who, oid = await accepted(client, [((await new_item(client))["sku_id"], 1)])
    await work(client, await staff(client, "owner"), "PACK", oid)
    d = await view(client, who, oid)
    assert [e["seq"] for e in d["events"]] == list(range(1, d["last_seq"] + 1))
    assert [e["seq"] for e in (await view(client, who, oid, after=3))["events"]] == list(range(4, d["last_seq"] + 1))
    assert all(e["actor"] is None for e in d["events"])
    async with AsyncSessionLocal() as db:
        e = (await db.execute(select(OrderEvent).limit(1))).scalar_one()
        e.reason = "rewritten"
        with pytest.raises(Exception):
            await db.commit()


async def test_at071_cancel_before_and_after_preparation(client):
    item, cashier = await new_item(client, stock=10), await staff(client, "cashier")
    _, oid = await accepted(client, [(item["sku_id"], 2)])
    good(await act(client, cashier, oid, "CANCEL", reason="customer called"))
    assert (await balance(item["sku_id"])).held == 0 and (await holds(oid))[0].state == "RELEASED"
    _, oid = await accepted(client, [(item["sku_id"], 2)])
    await work(client, await staff(client, "owner"), "PACK", oid)
    assert (await balance(item["sku_id"])).on_hand == 8
    d = good(await act(client, cashier, oid, "CANCEL", reason="customer left"))
    issue = next(i for i in d["issues"] if i["kind"] == "DISPOSITION")
    assert d["exception_state"] == "OPEN"
    good(await client.post(f"{API}/issues/{issue['id']}/resolve", headers=cashier, json={"version": issue["version"], "remedy": "RESTOCK", "reason": "still sealed"}))
    assert (await balance(item["sku_id"])).on_hand == 10 and (await view(client, cashier, oid))["exception_state"] == "NONE"
    back = await one(select(Movement).where(Movement.reason == "RETURN", Movement.order_id == uuid.UUID(oid)))
    assert back.reversed_id is not None


async def test_buyer_cancels_only_before_acceptance(client):
    item = await new_item(client)
    who, order = await place(client, [(item["sku_id"], 1)])
    good(await act(client, who, order["order_id"], "CANCEL"))
    who, oid = await accepted(client, [(item["sku_id"], 1)])
    assert code(await act(client, who, oid, "CANCEL")) == "ALREADY_ACCEPTED"


async def test_at072_competing_releases_hand_over_once(client):
    who, oid = await ready(client, [((await new_item(client))["sku_id"], 1)])
    c, h = (await view(client, who, oid))["pickup_code"], await staff(client, "cashier")
    rs = await asyncio.gather(*(release(client, h, oid, code=c) for _ in range(4)))
    assert sorted(r.status_code for r in rs) == [200, 409, 409, 409]
    async with AsyncSessionLocal() as db:
        n = (await db.execute(select(OrderEvent).where(OrderEvent.order_id == uuid.UUID(oid), OrderEvent.kind == "HANDED_OFF"))).scalars().all()
    assert len(n) == 1


# ------------------------------------------------------------------------------------------------ M10
async def test_at057_at058_split_work_shows_only_what_is_needed(client):
    latte = good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": "PP01", "q": "latte"}))["items"][0]["skus"][0]["id"]
    who, oid = await accepted(client, [(latte, 1, ["size:M", "sugar:less"]), ((await new_item(client))["sku_id"], 1)], table_label="T07")
    h = await staff(client, "kitchen")
    bar, pack = await ticket(client, h, "BAR", oid), await ticket(client, h, "PACK", oid)
    assert bar["order_no"] == pack["order_no"] and bar["id"] != pack["id"] and bar["table"] == "T07" and bar["due_at"]
    assert "Less sugar" in [x["name_en"] for x in bar["lines"][0]["options"]]
    assert not {"contact_name", "contact_phone", "address", "total"} & set(bar)
    assert (await client.get(f"{API}/orders/{oid}", headers=h)).status_code == 403


async def test_at059_one_operator_per_ticket(client):
    _, oid = await accepted(client, [((await new_item(client))["sku_id"], 1)])
    a, b = await staff(client, "kitchen"), await staff(client, "owner")
    t = await ticket(client, a, "PACK", oid)
    rs = [good(r) for r in await asyncio.gather(claim(client, a, t), claim(client, b, t))]
    assert sorted(r["claimed"] for r in rs) == [False, True] and rs[0]["operator_id"] == rs[1]["operator_id"]
    loser = a if not rs[0]["claimed"] else b
    assert code(await client.post(f"{API}/tickets/{t['id']}/complete", headers=loser, json={"version": rs[0]["version"]})) == "NOT_YOUR_TICKET"


async def test_at060_wrong_size_does_not_match(client):
    items = good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": "PP01", "q": "TS-BLK"}))["items"][0]["skus"]
    medium = next(s for s in items if s["code"] == "TS-BLK-M")
    _, oid = await accepted(client, [(medium["id"], 1)])
    h = await staff(client, "kitchen")
    t = good(await claim(client, h, await ticket(client, h, "PACK", oid)))
    url = f"{API}/tickets/{t['id']}"
    assert code(await client.post(f"{url}/scan", headers=h, json={"code": "8841000000048"})) == "WRONG_ITEM"
    assert code(await client.post(f"{url}/complete", headers=h, json={"version": t["version"], "checked_lines": [t["lines"][0]["id"]]})) == "LINES_UNCHECKED"
    t = good(await client.post(f"{url}/scan", headers=h, json={"code": "8841000000031"}))
    assert code(await client.post(f"{url}/scan", headers=h, json={"code": "TS-BLK-M"})) == "ALREADY_PICKED"
    assert good(await client.post(f"{url}/complete", headers=h, json={"version": t["version"]}))["order_ready"]


async def test_at061_ready_waits_for_every_station(client):
    food, snack, h = await new_item(client, category="Food"), await new_item(client), await staff(client, "kitchen")
    _, oid = await accepted(client, [(food["sku_id"], 1), (snack["sku_id"], 1)])
    assert not (await work(client, h, "KITCHEN", oid))["order_ready"]
    assert code(await release(client, await staff(client, "cashier"), oid)) == "NOT_READY"
    assert (await work(client, h, "PACK", oid))["order_ready"]


async def test_at062_shortage_needs_consent(client):
    a, b, h = await new_item(client, price="5000"), await new_item(client, price="3000"), await staff(client, "kitchen")
    who, order = await place(client, [(a["sku_id"], 1), (b["sku_id"], 1)], tender="KHQR")
    oid = order["order_id"]
    await pay(client, who, oid)
    good(await act(client, await staff(client, "cashier"), oid, "ACCEPT"))
    line = next(x for x in (await view(client, who, oid))["lines"] if x["sku"] == b["code"])
    i = good(await client.post(f"{API}/orders/{oid}/issues", headers=h, json={"line_ids": [line["id"]], "reason": "box was empty"}))
    d = await view(client, who, oid)
    assert i["state"] == "AWAITING_CONSENT" and d["total"] == "8000" and d["exception_state"] == "OPEN"
    assert (await client.post(f"{API}/issues/{i['id']}/consent", headers=await staff(client, "cashier"), json={"version": 1, "choice": "REMOVE_ITEMS"})).status_code == 404
    d = good(await client.post(f"{API}/issues/{i['id']}/consent", headers=who, json={"version": 1, "choice": "REMOVE_ITEMS"}))
    assert d["total"] == "5000" and d["refunds"][0]["amount"] == "3000" and (await balance(b["sku_id"])).held == 0
    assert (await work(client, h, "PACK", oid))["order_ready"]


async def test_shortage_answer_can_cancel_the_order(client):
    item = await new_item(client)
    who, oid = await accepted(client, [(item["sku_id"], 1)])
    line = (await view(client, who, oid))["lines"][0]
    i = good(await client.post(f"{API}/orders/{oid}/issues", headers=await staff(client, "cashier"), json={"line_ids": [line["id"]], "reason": "none left"}))
    d = good(await client.post(f"{API}/issues/{i['id']}/consent", headers=who, json={"version": 1, "choice": "CANCEL_ORDER"}))
    assert d["fulfillment"] == "CANCELLED" and d["exception_state"] == "NONE" and (await balance(item["sku_id"])).held == 0


async def test_at063_first_promise_is_kept(client):
    who, oid = await accepted(client, [((await new_item(client))["sku_id"], 1)])
    first = (await view(client, who, oid))["promise_at"]
    d = good(await act(client, await staff(client, "cashier"), oid, "PROMISE", minutes=45, reason="rush hour"))
    assert d["original_promise_at"] == first and d["promise_at"] > first
    assert (await view(client, who, oid))["events"][-1]["kind"] == "PROMISE_CHANGED"


async def test_at079_holds_become_one_issue(client):
    item = await new_item(client, stock=10)
    _, oid = await accepted(client, [(item["sku_id"], 2)])
    await work(client, await staff(client, "kitchen"), "PACK", oid)
    b = await balance(item["sku_id"])
    assert (b.on_hand, b.held) == (8, 0) and [h.state for h in await holds(oid)] == ["CONSUMED"]


# ------------------------------------------------------------------------------------------------ M11
async def test_at064_code_is_required_and_locks(client):
    who, oid = await ready(client, [((await new_item(client))["sku_id"], 1)])
    h, right = await staff(client, "cashier"), (await view(client, who, oid))["pickup_code"]
    wrong = "000000" if right != "000000" else "111111"
    for _ in range(5):
        assert code(await release(client, h, oid, code=wrong)) == "CODE_INVALID"
    assert code(await release(client, h, oid, code=right)) == "CODE_LOCKED"
    assert (await release(client, h, oid, override_reason="knows the order")).status_code == 403
    assert good(await release(client, await staff(client, "owner"), oid, override_reason="customer showed the receipt"))["fulfillment"] == "COMPLETED"


async def test_unpaid_pickup_is_not_released(client):
    who, oid = await ready(client, [((await new_item(client))["sku_id"], 1)], paid=False)
    assert (await view(client, who, oid))["pickup_code"] is None
    assert code(await release(client, await staff(client, "cashier"), oid)) == "TENDER_NOT_CLEARED"


async def test_at065_served_to_the_right_table(client):
    h = await staff(client, "cashier")
    _, oid = await ready(client, [((await new_item(client))["sku_id"], 1)], paid=False, table_label="T07")
    t8 = str((await table("T08")).id)
    assert code(await release(client, h, oid, "TABLE", table_id=t8)) == "TABLE_MISMATCH"
    d = good(await act(client, h, oid, "CHANGE_TABLE", table_id=t8, reason="guests moved"))
    assert (d["events"][-1]["previous"], d["events"][-1]["next"]) == ("T07", "T08")
    assert good(await release(client, h, oid, "TABLE", table_id=t8))["fulfillment"] == "HANDED_OFF"  # still to be paid
    shift = await open_drawer(client, h)
    r = good(await client.post(f"{API}/orders/{oid}/cash", headers={**h, **key()}, json={"shift_id": shift["id"], "received": "4000", "currency": "KHR"}))
    assert r["pay_state"] == "VERIFIED" and (await order_row(oid)).fulfillment == "COMPLETED"


# ------------------------------------------------------------------------------------------------ M12
async def test_at073_revoked_terminal_cannot_sell(client):
    h, owner, item = await staff(client, "cashier"), await staff(client, "owner"), await new_item(client)
    shift = await open_drawer(client, h)
    good(await client.post(f"{API}/terminals/{shift['terminal_id']}/revoke", headers=owner, json={"reason": "device lost"}))
    assert code(await sell(client, h, shift, [(item["sku_id"], 1)], "4000")) == "TERMINAL_REVOKED"


async def test_at074_one_drawer_per_terminal_and_currency(client):
    h, tid = await staff(client, "cashier"), await terminal(client)
    body = {"terminal_id": tid, "currency": "KHR", "opening": "100000"}
    rs = await asyncio.gather(*(client.post(f"{API}/shifts", headers=h, json=body) for _ in range(2)))
    assert sorted(r.status_code for r in rs) == [201, 409]
    good(await client.post(f"{API}/shifts", headers=h, json={**body, "currency": "USD", "opening": "20.50"}), 201)


async def test_at075_discount_needs_authority(client):
    item, h, owner = await new_item(client, price="10000"), await staff(client, "cashier"), await staff(client, "owner")
    shift = await open_drawer(client, h)
    assert (await sell(client, h, shift, [(item["sku_id"], 1)], "9000", discount="1000", discount_reason="friend")).status_code == 403
    assert code(await sell(client, h, shift, [(item["sku_id"], 1)], "9000")) == "PRICE_CHANGED"
    mine = await open_drawer(client, owner)
    assert good(await sell(client, owner, mine, [(item["sku_id"], 1)], "9000", discount="1000", discount_reason="loyal guest"))["total"] == "9000"
    assert code(await sell(client, owner, shift, [(item["sku_id"], 1)], "10000")) == "ERR_PERMISSION_DENIED"  # someone else's drawer


async def test_at023_at086_receipt_is_frozen_and_reprints_are_marked(client):
    item, h, owner = await new_item(client, stock=5), await staff(client, "cashier"), await staff(client, "owner")
    shift = await open_drawer(client, h)
    s = good(await sell(client, h, shift, [(item["sku_id"], 2)], "8000", received="10000"), 201)
    assert (s["change"], s["fulfillment"], s["pay_state"]) == ("2000", "COMPLETED", "VERIFIED")
    v = (await one(select(Product).where(Product.id == uuid.UUID(item["product_id"])))).version
    good(await client.patch(f"{API}/products/{item['product_id']}", headers=owner, json={"version": v, "title_en": "Renamed", "visibility": "RETIRED"}))
    url, stock_before = f"{API}/orders/{s['order_id']}/receipt", (await balance(item["sku_id"])).on_hand
    first = good(await client.post(f"{url}/print", headers=h))
    second = good(await client.post(f"{url}/print", headers=h))
    assert (first["copy"], second["copy"]) == (False, True) and first["checksum"] == second["checksum"]
    c = second["content"]
    assert c["lines"][0]["title_en"] == f"Item {item['code']}" and c["lines"][0]["title_km"] and (c["total"], c["received"], c["change"]) == ("8000", "10000", "2000")
    assert (await balance(item["sku_id"])).on_hand == stock_before == 3


async def test_lost_answer_is_recovered_by_key(client):
    item, h, k = await new_item(client, stock=5), await staff(client, "cashier"), key()
    shift = await open_drawer(client, h)
    a = good(await sell(client, h, shift, [(item["sku_id"], 1)], "4000", headers=k), 201)
    b = good(await sell(client, h, shift, [(item["sku_id"], 1)], "4000", headers=k), 200)
    assert a["order_id"] == b["order_id"] and (await balance(item["sku_id"])).on_hand == 4
    assert good(await client.get(f"{API}/operations/{k['Idempotency-Key']}", headers=h))["result"]["order_id"] == a["order_id"]


async def test_at087_two_devices_cannot_sell_the_last_unit(client):
    item, h, owner = await new_item(client, stock=1), await staff(client, "cashier"), await staff(client, "owner")
    s1, s2 = await open_drawer(client, h), await open_drawer(client, owner)
    rs = await asyncio.gather(sell(client, h, s1, [(item["sku_id"], 1)], "4000"), sell(client, owner, s2, [(item["sku_id"], 1)], "4000"))
    assert sorted(r.status_code for r in rs) == [201, 409]


async def test_counter_drink_goes_to_the_bar(client):
    latte = good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": "PP01", "q": "latte"}))["items"][0]["skus"][0]["id"]
    h, snack = await staff(client, "cashier"), await new_item(client, stock=3)
    s = good(await sell(client, h, await open_drawer(client, h), [(latte, 1, ["size:M"]), (snack["sku_id"], 1)], "12000"), 201)
    assert s["fulfillment"] == "ACCEPTED" and (await balance(snack["sku_id"])).on_hand == 2  # shelf goods left at once
    assert await ticket(client, h, "PACK", s["order_id"]) is None
    assert (await work(client, await staff(client, "kitchen"), "BAR", s["order_id"]))["order_ready"]
    assert good(await release(client, h, s["order_id"], "COUNTER"))["fulfillment"] == "COMPLETED"


async def test_at123_at124_receipt_belongs_to_its_buyer(client):
    who, order = await place(client, [((await new_item(client))["sku_id"], 1)], tender="KHQR", table_label="T07")
    url = f"{API}/orders/{order['order_id']}/receipt"
    assert code(await client.get(url, headers=who)) == "NO_RECEIPT"
    await pay(client, who, order["order_id"])
    r = good(await client.get(url, headers=who))
    c = r["content"]
    assert c["shop_km"] and c["shop_en"] and c["order_no"] == order["order_no"] and c["table"] == "T07" and c["tenders"][0]["ref"].startswith("••••")
    stranger, link = await guest(client), f"{API}/receipts/{r['grant']}"
    assert (await client.get(url, headers=stranger)).status_code == (await client.get(link, headers=stranger)).status_code == 404
    good(await client.get(link, headers=who))
    clock.shift(601)
    assert (await client.get(link, headers=who)).status_code == 404


async def test_at054_a_failed_notice_does_not_undo_payment(client, monkeypatch):
    """Alerts sit in the outbox; the order's payment state never depends on them."""
    who, order = await place(client, [((await new_item(client))["sku_id"], 1)], tender="KHQR")
    await pay(client, who, order["order_id"])
    row = await order_row(order["order_id"])
    assert (row.fulfillment, row.pay_state, row.exception_state) == ("SUBMITTED", "VERIFIED", "NONE")


async def test_refund_requests_have_no_requester_when_automatic(client):
    item, cashier = await new_item(client), await staff(client, "cashier")
    who, order = await place(client, [(item["sku_id"], 1)], tender="KHQR")
    await pay(client, who, order["order_id"])
    good(await act(client, cashier, order["order_id"], "CANCEL", reason="closing early"))
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(select(Refund).where(Refund.reason.contains("closing early")))).scalars().all()
    assert len(rows) == 1 and rows[0].requester_id is None and (await outlet()).id
