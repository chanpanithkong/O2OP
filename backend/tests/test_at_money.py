"""SRS acceptance tests, M14 and M15: KHQR confirmation, cash, refunds and shift close."""
import asyncio
from decimal import Decimal
import json
import uuid

import pytest
from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.models.money import Callback, CashMove, Intent, Payment, PaymentCase, Refund, SandboxTransfer
from app.models.orders import OrderEvent, Receipt
from app.services import clock, paying
from app.services.khqr import Inquiry, Sandbox, callback_body
from tests.helpers import API, act, balance, code, good, guest, key, khqr, new_item, one, open_drawer, order_row, pay, place, sell, staff

pytestmark = pytest.mark.asyncio
HOOK = f"{API}/webhooks/payway"


async def waiting(client, price="21000", stock=5) -> tuple[dict, str, dict, dict]:
    """A KHQR order with its QR on screen. Returns buyer, order id, attempt and item."""
    item = await new_item(client, stock=stock, price=price)
    who, order = await place(client, [(item["sku_id"], 1)], tender="KHQR")
    return who, order["order_id"], await khqr(client, who, order["order_id"]), item


async def bank(intent_id: str, **changes) -> SandboxTransfer:
    """Put a transfer in the bank's own books without telling anyone."""
    async with AsyncSessionLocal() as db:
        i = (await db.execute(select(Intent).where(Intent.id == uuid.UUID(intent_id)))).scalar_one()
        t = SandboxTransfer(**{"merchant_ref": i.merchant_ref, "transfer_ref": f"B{uuid.uuid4().hex[:14]}", "account_ref": i.receiver_ref, "amount": i.amount, "currency": i.currency, "status": "PAID", **changes})
        db.add(t)
        await db.commit()
        return t


async def send(client, body: bytes, signature: str | None = None):
    return await client.post(HOOK, content=body, headers={"X-PayWay-HMAC-SHA512": Sandbox.sign(body) if signature is None else signature, "Content-Type": "application/json"})


async def count(model, *where) -> int:
    async with AsyncSessionLocal() as db:
        return (await db.execute(select(func.count()).select_from(model).where(*where))).scalar()


async def cases(order_id: str) -> list[PaymentCase]:
    async with AsyncSessionLocal() as db:
        return list((await db.execute(select(PaymentCase).where(PaymentCase.order_id == uuid.UUID(order_id)))).scalars())


async def cash_sale(client, price="10000") -> tuple[dict, dict, str]:
    h, item = await staff(client, "cashier"), await new_item(client, price=price)
    shift = await open_drawer(client, h)
    s = good(await sell(client, h, shift, [(item["sku_id"], 1)], price), 201)
    return shift, s, str((await one(select(Payment).where(Payment.order_id == uuid.UUID(s["order_id"])))).id)


# ------------------------------------------------------------------------------------------------ M14
async def test_at089_fixed_amount_qr(client):
    _, _, i, _ = await waiting(client)
    assert "5405" + "21000" in i["qr"] and "5303116" in i["qr"] and (i["amount"], i["currency"], i["payee"]) == ("21000", "KHR", "CHAN CAFE")


async def test_at090_refresh_keeps_the_deadline(client):
    who, oid, i, _ = await waiting(client)
    clock.shift(40)
    again = await khqr(client, who, oid)
    assert (again["id"], again["expires_at"], again["qr"]) == (i["id"], i["expires_at"], i["qr"]) and again["seconds_left"] <= 80
    assert (await client.post(f"{API}/orders/{oid}/khqr", headers=await guest(client))).status_code == 404


async def test_at091_at097_coming_back_proves_nothing(client):
    who, oid, i, _ = await waiting(client)
    s = good(await client.get(f"{API}/payments/{i['id']}/status", headers=who, params={"status": "success", "screenshot": "yes"}))
    assert s["state"] == "PENDING" and (await order_row(oid)).pay_state == "AWAITING"
    assert (await client.get(f"{API}/payments/{i['id']}/status", headers=await guest(client))).status_code == 404


async def test_at092_bad_signature_is_refused(client):
    _, oid, i, _ = await waiting(client)
    t = await bank(i["id"])
    body = callback_body("EV-" + t.transfer_ref, t.account_ref, t.merchant_ref)
    n = await count(Callback)
    for sig in ("", "AAAA", Sandbox.sign(body + b" ")):
        assert (await send(client, body, sig)).status_code == 401
    assert await count(Callback) == n and (await order_row(oid)).pay_state == "AWAITING"
    assert (await send(client, b'{"x":1}')).status_code == 400


async def test_at093_callback_survives_a_crash_after_the_answer(client, monkeypatch):
    _, oid, i, _ = await waiting(client)
    t = await bank(i["id"])
    real = Sandbox.inquire

    async def down(self, ref):
        raise ConnectionError("provider is down")

    monkeypatch.setattr(Sandbox, "inquire", down)
    body = callback_body("EV-" + t.transfer_ref, t.account_ref, t.merchant_ref)
    for _ in range(2):  # the second delivery is the same row
        assert (await send(client, body)).json() == {"status": "received"}
    assert await count(Callback, Callback.event_ref == "EV-" + t.transfer_ref, Callback.state == "PENDING") == 1
    assert (await order_row(oid)).pay_state == "AWAITING"
    monkeypatch.setattr(Sandbox, "inquire", real)
    await paying.drain_inbox()
    assert (await order_row(oid)).pay_state == "VERIFIED" and await count(Callback, Callback.event_ref == "EV-" + t.transfer_ref, Callback.state == "DONE") == 1


async def test_at094_claimed_success_with_pending_inquiry(client):
    _, oid, i, _ = await waiting(client)
    t = await bank(i["id"], status="PENDING")
    assert (await send(client, callback_body("EV-" + t.transfer_ref, t.account_ref, t.merchant_ref))).status_code == 200
    assert (await order_row(oid)).pay_state == "AWAITING" and await count(Payment, Payment.order_id == uuid.UUID(oid)) == 0


@pytest.mark.parametrize("change", [{"amount": Decimal(20000)}, {"currency": "USD"}, {"account_ref": "someone.else@sandbox"}])
async def test_at095_every_field_must_match(client, change):
    _, oid, i, _ = await waiting(client)
    await bank(i["id"], **change)
    await paying.settle(uuid.UUID(i["id"]))
    c = await cases(oid)
    assert (await order_row(oid)).pay_state == "AWAITING" and [x.type for x in c] == ["MISMATCH"]
    await paying.settle(uuid.UUID(i["id"]))
    assert len(await cases(oid)) == 1


async def test_at096_parallel_workers_apply_once(client):
    _, oid, i, _ = await waiting(client)
    await bank(i["id"])
    await asyncio.gather(*(paying.settle(uuid.UUID(i["id"])) for _ in range(4)))
    o = uuid.UUID(oid)
    assert await count(Payment, Payment.order_id == o) == 1 and await count(Receipt, Receipt.order_id == o) == 1
    assert await count(OrderEvent, OrderEvent.order_id == o, OrderEvent.kind == "PAYMENT_VERIFIED") == 1


async def test_at098_polling_finds_a_silent_payment(client):
    _, oid, i, _ = await waiting(client)
    await bank(i["id"])
    await paying.poll_missing()
    assert (await order_row(oid)).pay_state == "AWAITING"  # not due yet
    clock.shift(6)
    await paying.poll_missing()
    assert (await order_row(oid)).pay_state == "VERIFIED"


async def test_at099_qr_hides_at_120_and_stock_frees_at_150(client):
    who, oid, i, item = await waiting(client)

    async def status():
        return good(await client.get(f"{API}/payments/{i['id']}/status", headers=who))

    clock.shift(120)
    s = await status()
    assert s["qr"] is None and s["state"] == "VERIFYING"
    await paying.expire_due()
    assert (await balance(item["sku_id"])).held == 1
    clock.shift(30)
    await asyncio.gather(paying.expire_due(), paying.expire_due())
    b = await balance(item["sku_id"])
    assert (b.held, b.on_hand) == (0, 5) and (await order_row(oid)).fulfillment == "EXPIRED" and (await status())["state"] == "EXPIRED"


async def test_at099_money_inside_the_grace_period_counts(client):
    _, oid, i, _ = await waiting(client)
    clock.shift(140)
    await bank(i["id"])
    clock.shift(11)
    await paying.expire_due()  # asks the provider before giving up
    assert ((await order_row(oid)).pay_state, (await order_row(oid)).fulfillment) == ("VERIFIED", "SUBMITTED")


async def test_at100_late_money_becomes_one_case(client):
    _, oid, i, item = await waiting(client, stock=1)
    clock.shift(151)
    await paying.expire_due()
    await place(client, [(item["sku_id"], 1)])  # the unit is sold to someone else
    await bank(i["id"])
    for _ in range(2):
        await paying.settle(uuid.UUID(i["id"]))
    c = await cases(oid)
    row = await order_row(oid)
    assert [x.type for x in c] == ["LATE_FUNDS"] and row.fulfillment == "EXPIRED" and row.pay_state != "VERIFIED"
    fin, owner = await staff(client, "finance"), await staff(client, "owner")
    assert (await client.get(f"{API}/payment-cases", headers=await staff(client, "cashier"))).status_code == 403
    good(await client.post(f"{API}/payment-cases/{c[0].id}/resolve", headers=fin, json={"version": 1, "action": "REFUND", "reason": "goods were resold"}))
    r = next(x for x in good(await client.get(f"{API}/refunds", headers=fin)) if x["order_id"] == oid)
    body = {"version": r["version"], "approve": True, "reason": "agreed"}
    assert (await client.post(f"{API}/refunds/{r['id']}/approve", headers=fin, json=body)).status_code == 403
    assert good(await client.post(f"{API}/refunds/{r['id']}/approve", headers=owner, json=body))["state"] == "CONFIRMED"


async def test_at100_second_transfer_is_a_duplicate(client):
    _, oid, i, _ = await waiting(client)
    await bank(i["id"])
    await paying.settle(uuid.UUID(i["id"]))
    await bank(i["id"])
    await paying.settle(uuid.UUID(i["id"]))
    assert [x.type for x in await cases(oid)] == ["DUPLICATE"] and (await order_row(oid)).pay_state == "VERIFIED"


async def test_payment_and_expiry_race_has_one_winner(client):
    _, oid, i, item = await waiting(client)
    clock.shift(151)
    await bank(i["id"])
    await asyncio.gather(paying.settle(uuid.UUID(i["id"])), paying.expire_order(uuid.UUID(oid)), paying.expire_order(uuid.UUID(oid)))
    row, b = await order_row(oid), await balance(item["sku_id"])
    if row.pay_state == "VERIFIED":
        assert row.fulfillment == "SUBMITTED" and b.held == 1
    else:
        assert row.fulfillment == "EXPIRED" and b.held == 0 and len(await cases(oid)) == 1


async def test_at101_no_cash_while_khqr_is_open(client):
    h, item = await staff(client, "cashier"), await new_item(client)
    _, order = await place(client, [(item["sku_id"], 1)])
    shift, oid = await open_drawer(client, h), order["order_id"]
    await khqr(client, h, oid)
    body = {"shift_id": shift["id"], "received": "4000", "currency": "KHR"}
    assert code(await client.post(f"{API}/orders/{oid}/cash", headers={**h, **key()}, json=body)) == "TENDER_UNRESOLVED"
    clock.shift(151)
    await paying.expire_due()
    assert (await order_row(oid)).fulfillment == "SUBMITTED"  # the counter order itself is still valid
    assert good(await client.post(f"{API}/orders/{oid}/cash", headers={**h, **key()}, json=body))["pay_state"] == "VERIFIED"


async def test_counter_khqr_sale_completes_on_payment(client):
    h, item = await staff(client, "cashier"), await new_item(client, stock=2)
    shift = await open_drawer(client, h)
    s = good(await sell(client, h, shift, [(item["sku_id"], 1)], "4000", tender="KHQR"), 201)
    assert s["pay_state"] == "AWAITING" and s["intent_id"]
    r = await client.post(f"{API}/shifts/{shift['id']}/close", headers=h, json={"version": shift["version"], "counted": "100000"})
    assert code(r) == "TENDER_UNRESOLVED"
    await pay(client, h, s["order_id"])
    assert (await order_row(s["order_id"])).fulfillment == "COMPLETED" and (await balance(item["sku_id"])).on_hand == 1


async def test_sandbox_is_closed_outside_development(client, monkeypatch):
    from app.core.config import get_settings

    who, _, i, _ = await waiting(client)
    monkeypatch.setattr(get_settings(), "ENVIRONMENT", "production")
    assert (await client.post(f"{API}/sandbox/payments/{i['id']}", headers=who, json={})).status_code == 404
    shop = good(await client.get(f"{API}/shops/chan-cafe/storefront"))
    assert all("KHQR" not in o["tenders"] for o in shop["outlets"])


# ------------------------------------------------------------------------------------------------ M12, M15
async def test_at102_received_less_change(client):
    h, item = await staff(client, "cashier"), await new_item(client, price="21000")
    _, order = await place(client, [(item["sku_id"], 1)])
    shift, url, k = await open_drawer(client, h, "0"), f"{API}/orders/{order['order_id']}/cash", key()
    body = {"shift_id": shift["id"], "received": "25000", "currency": "KHR"}
    assert code(await client.post(url, headers={**h, **key()}, json={**body, "received": "20000"})) == "INSUFFICIENT_TENDER"
    assert code(await client.post(url, headers={**h, **key()}, json={**body, "currency": "USD"})) == "CURRENCY_MISMATCH"
    rs = await asyncio.gather(*(client.post(url, headers={**h, **k}, json=body) for _ in range(2)))
    assert {good(r)["change"] for r in rs} == {"4000"}
    async with AsyncSessionLocal() as db:
        moves = (await db.execute(select(CashMove.kind, CashMove.amount).where(CashMove.shift_id == uuid.UUID(shift["id"])).order_by(CashMove.seq))).all()
    assert [tuple(m) for m in moves] == [("TENDER", 25000), ("CHANGE", 4000)]
    assert code(await client.post(url, headers={**h, **key()}, json=body)) == "NOT_PAYABLE"


async def test_at105_cap_and_second_person(client):
    shift, s, pid = await cash_sale(client)
    h, owner, fin, url = await staff(client, "cashier"), await staff(client, "owner"), await staff(client, "finance"), f"{API}/payments/{pid}/refunds"
    r = good(await client.post(url, headers=owner, json={"amount": "8000", "reason": "wrong drink"}))
    e = await client.post(url, headers=owner, json={"amount": "3000", "reason": "more"})
    assert code(e) == "REFUND_CAP" and e.json()["error"]["details"]["refundable"] == "2000"
    body = {"version": 1, "approve": True, "reason": "checked", "shift_id": shift["id"]}
    path = f"{API}/refunds/{r['id']}/approve"
    assert (await client.post(path, headers=h, json=body)).status_code == 403
    assert (await client.post(path, headers=owner, json=body)).status_code == 403
    assert code(await client.post(path, headers=fin, json={**body, "shift_id": None})) == "SHIFT_REQUIRED"
    rs = await asyncio.gather(*(client.post(path, headers=fin, json=body) for _ in range(2)))
    assert sorted(x.status_code for x in rs) == [200, 409]
    assert (await order_row(s["order_id"])).pay_state == "PARTIALLY_REFUNDED" and await count(CashMove, CashMove.source_ref == f"refund:{r['id']}") == 1


async def test_at105_parallel_requests_respect_the_cap(client):
    _, _, pid = await cash_sale(client)
    h = await staff(client, "owner")
    rs = await asyncio.gather(*(client.post(f"{API}/payments/{pid}/refunds", headers=h, json={"amount": "6000", "reason": "double tap"}) for _ in range(3)))
    assert sorted(r.status_code for r in rs) == [201, 409, 409]


async def test_at106_unknown_payout_stays_reserved(client, monkeypatch):
    who, oid, i, _ = await waiting(client)
    await bank(i["id"])
    await paying.settle(uuid.UUID(i["id"]))
    pid = str((await one(select(Payment).where(Payment.order_id == uuid.UUID(oid)))).id)
    owner, fin, real = await staff(client, "owner"), await staff(client, "finance"), Sandbox.refund
    r = good(await client.post(f"{API}/payments/{pid}/refunds", headers=owner, json={"amount": "21000", "reason": "order lost"}))

    async def silence(self, *a):
        raise TimeoutError

    monkeypatch.setattr(Sandbox, "refund", silence)
    assert good(await client.post(f"{API}/refunds/{r['id']}/approve", headers=fin, json={"version": 1, "approve": True, "reason": "agreed"}))["state"] == "SUBMITTED"
    assert code(await client.post(f"{API}/payments/{pid}/refunds", headers=owner, json={"amount": "1000", "reason": "again"})) == "REFUND_CAP"
    assert good(await client.post(f"{API}/refunds/{r['id']}/check", headers=fin))["state"] == "SUBMITTED"
    monkeypatch.setattr(Sandbox, "refund", real)
    for _ in range(2):
        assert good(await client.post(f"{API}/refunds/{r['id']}/check", headers=fin))["state"] == "CONFIRMED"
    assert (await order_row(oid)).pay_state == "REFUNDED" and who
    assert await count(OrderEvent, OrderEvent.order_id == uuid.UUID(oid), OrderEvent.kind == "REFUNDED") == 1


async def test_at108_blind_count_variance_and_freeze(client):
    h, fin, item = await staff(client, "cashier"), await staff(client, "finance"), await new_item(client, price="47000")
    shift = await open_drawer(client, h)
    good(await sell(client, h, shift, [(item["sku_id"], 1)], "47000", received="50000"), 201)
    o = await order_row(good(await client.get(f"{API}/orders", headers=h))[0]["id"])
    mine = next(s for s in good(await client.get(f"{API}/shifts", headers=h, params={"outlet_id": str(o.outlet_id)})) if s["id"] == shift["id"])
    assert mine["expected"] is None  # the cashier counts without seeing the target
    d = good(await client.post(f"{API}/shifts/{shift['id']}/close", headers=h, json={"version": mine["version"], "counted": "146000"}))
    c = d["closing"]
    assert (c["expected"], c["counted"], c["variance"]) == ("147000", "146000", "-1000")
    assert code(await sell(client, h, shift, [(item["sku_id"], 1)], "47000")) == "SHIFT_CLOSED"
    url = f"{API}/closings/{c['id']}/approve"
    assert (await client.post(url, headers=h, json={"version": 1, "explanation": "fine"})).status_code == 403
    assert code(await client.post(url, headers=fin, json={"version": 1})) == "REASON_REQUIRED"
    done = good(await client.post(url, headers=fin, json={"version": 1, "explanation": "gave too much change"}))
    assert done["state"] == "CLOSED" and done["closing"]["statement"] == c["statement"]


async def test_changed_callback_opens_a_case(client):
    _, oid, i, _ = await waiting(client)
    t = await bank(i["id"], status="PENDING")
    body = callback_body("EV-X" + t.transfer_ref, t.account_ref, t.merchant_ref)
    good_body = json.loads(body)
    assert (await send(client, body)).status_code == 200
    assert (await send(client, json.dumps({**good_body, "status": "REFUSED"}).encode())).status_code == 200
    assert [x.type for x in await cases(oid)] == ["CALLBACK_CHANGED"]


async def test_refund_after_rejection_returns_everything(client):
    who, oid, i, _ = await waiting(client)
    await bank(i["id"])
    await paying.settle(uuid.UUID(i["id"]))
    good(await act(client, await staff(client, "cashier"), oid, "REJECT", reason="no power"))
    async with AsyncSessionLocal() as db:
        r = (await db.execute(select(Refund).join(Payment, Payment.id == Refund.payment_id).where(Payment.order_id == uuid.UUID(oid)))).scalar_one()
    assert r.amount == 21000 and Inquiry("PAID").status == "PAID"
    good(await client.post(f"{API}/refunds/{r.id}/approve", headers=await staff(client, "finance"), json={"version": 1, "approve": True, "reason": "rejected order"}))
    d = good(await client.get(f"{API}/orders/{oid}", headers=who))
    assert (d["pay_state"], d["fulfillment"]) == ("REFUNDED", "REJECTED")
