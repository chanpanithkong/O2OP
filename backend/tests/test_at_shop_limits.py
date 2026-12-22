"""NFR-013 for the Phase 2 modules: staff see and change records of their own shop and outlet only."""
from datetime import timedelta
from decimal import Decimal
import uuid

import pytest

from app.core.database import AsyncSessionLocal
from app.models.identity import Grant
from app.models.money import Payment, Terminal
from app.models.orders import Order
from app.models.settlement import CodEntry
from app.services import clock
from tests.helpers import API, good, new_item, outlet, place, staff
from tests.test_at_setup import new_owner, new_shop, new_staff, phone_buyer

pytestmark = pytest.mark.asyncio
REPORTS = ["SALES_BY_CHANNEL", "ORDER_FUNNEL", "STOCK_EXCEPTIONS", "SETTLEMENT_RECON", "DAILY_SALES_TAX", "ZONE_PERFORMANCE", "RECEIVABLE_AGING", "REWARDS_LIABILITY", "TELEGRAM_DELIVERY"]


async def _get(client, who, path, **params):
    return good(await client.get(f"{API}{path}", headers=who, params=params))


async def _refused(client, who, *calls):
    for method, path, body in calls:
        r = await client.request(method, f"{API}{path}", headers=who, json=body)
        assert r.status_code == 404, (method, path, r.status_code, r.text)


async def _save(*rows):
    async with AsyncSessionLocal() as db:
        db.add_all(rows)
        await db.commit()


def _order(o, **over) -> Order:
    return Order(**{**dict(
        id=uuid.uuid4(), shop_id=o.shop_id, outlet_id=o.id, public_no=f"{o.code}-L-{uuid.uuid4().hex[:6]}", buyer_ref="guest:limits", source="WEB", mode="DELIVERY",
        currency="KHR", tender="CASH", gross=Decimal(9000), discount=Decimal(0), tax=Decimal(0), total=Decimal(9000), pay_state="DUE_AT_COUNTER", fulfillment="READY", placed_at=clock.now(),
    ), **over})


async def _rival(client, phone):
    h, _ = await new_owner(client, phone)
    return h, (await new_shop(client, h))["shop"]["id"]


async def _binding(client, h, shop_id, outlet_id=None) -> str:
    c = good(await client.post(f"{API}/telegram/bindings/challenge", headers=h, json={"shop_id": str(shop_id), "outlet_id": outlet_id and str(outlet_id)}), 201)
    good(await client.post(f"{API}/telegram/bindings", json={"challenge_token": c["challenge_token"], "chat_id": "-100123"}))
    return c["binding_id"]


async def _receivable(client, h, o, sku_id) -> dict:
    acc = good(await client.post(f"{API}/business/accounts", headers=h, json={"shop_id": str(o.shop_id), "company_name": "Limits Co", "credit_limit": "500"}), 201)["id"]
    good(await client.post(f"{API}/business/accounts/{acc}/contract-prices", headers=h, json={"sku_id": str(sku_id), "unit_price": "1"}), 201)
    po = good(await client.post(f"{API}/business/purchase-orders", headers=h, json=_po(acc, o, sku_id, "buyer:limits")), 201)
    return {"account": acc, "po": po}


def _po(acc, o, sku_id, who="buyer:limits"):
    return {"account_id": acc, "outlet_id": str(o.id), "po_number": f"PO-{uuid.uuid4().hex[:6]}", "requester_ref": who, "lines": [{"sku_id": str(sku_id), "cases": 1}]}


async def test_b2b_stays_inside_the_shop(client):
    owner, finance, pp = await staff(client, "owner"), await staff(client, "finance"), await outlet()
    rival, rival_shop = await _rival(client, "012 180 001")
    sku = (await new_item(client, stock=50))["sku_id"]
    b = await _receivable(client, owner, pp, sku)
    acc, po = b["account"], b["po"]
    member, price = {"identity_ref": "buyer:spy"}, {"sku_id": sku, "unit_price": "0.01"}
    approve, base = {"revision_hash": po["revision_hash"]}, f"/business/accounts/{acc}"

    await _refused(client, rival,
        ("POST", "/business/accounts", {"shop_id": str(pp.shop_id), "company_name": "Intruder", "credit_limit": "1"}),
        ("POST", f"{base}/members", member), ("POST", f"{base}/contract-prices", price), ("GET", f"{base}/contract-prices", None), ("GET", f"{base}/statement", None),
        ("POST", "/business/purchase-orders", _po(acc, pp, sku)), ("POST", f"/business/purchase-orders/{po['id']}/approve", approve))
    good(await client.post(f"{API}/business/purchase-orders/{po['id']}/approve", headers=finance, json=approve))
    await _refused(client, rival, ("POST", f"/business/purchase-orders/{po['id']}/fulfill", None))
    rec = good(await client.post(f"{API}/business/purchase-orders/{po['id']}/fulfill", headers=owner))["receivable_id"]
    pay = {"receipt_ref": "BANK-1", "amount": "1"}
    await _refused(client, rival, ("POST", f"/receivables/{rec}/allocations", pay))
    good(await client.post(f"{API}/receivables/{rec}/allocations", headers=finance, json=pay), 201)

    for path, mine in (("/business/accounts", acc), ("/business/purchase-orders", po["id"]), ("/receivables", rec)):
        assert mine in [x["id"] for x in await _get(client, finance, path)]
        assert await _get(client, rival, path) == []
        assert await _get(client, rival, path, account_id=acc) == []

    # The rival's own account cannot carry this shop's goods or outlet
    own = good(await client.post(f"{API}/business/accounts", headers=rival, json={"shop_id": rival_shop, "company_name": "Rival Co", "credit_limit": "1"}), 201)["id"]
    await _refused(client, rival, ("POST", f"/business/accounts/{own}/contract-prices", price), ("POST", "/business/purchase-orders", _po(own, pp, sku)))


async def test_telegram_stays_inside_the_shop(client):
    owner, pp, sr = await staff(client, "owner"), await outlet(), await outlet("SR01")
    rival, rival_shop = await _rival(client, "012 180 002")
    mine, theirs = await _binding(client, owner, pp.shop_id, pp.id), await _binding(client, rival, rival_shop)
    order = _order(pp)
    oid = str(order.id)
    await _save(order)

    assert [x["id"] for x in await _get(client, rival, "/telegram/bindings")] == [theirs]
    listed = [x["id"] for x in await _get(client, owner, "/telegram/bindings")]
    assert mine in listed and theirs not in listed

    def alert(binding):
        return {"binding_id": binding, "order_id": oid, "status": "READY"}
    await _refused(client, rival,
        ("POST", "/telegram/bindings/challenge", {"shop_id": str(pp.shop_id)}), ("POST", "/telegram/bindings/challenge", {"shop_id": rival_shop, "outlet_id": str(sr.id)}),
        ("POST", "/telegram/notify-order", alert(mine)), ("POST", "/telegram/notify-order", alert(theirs)))
    assert good(await client.post(f"{API}/telegram/notify-order", headers=owner, json=alert(mine)))["state"] == "SENT"

    # The bot serves every shop, so one shop's owner cannot point it somewhere else
    hook = {"public_https_url": "https://evil.example.com", "dry_run": True}
    assert (await client.post(f"{API}/telegram/bot/set-webhook", headers=owner, json=hook)).status_code == 403
    good(await client.post(f"{API}/telegram/bot/set-webhook", headers=await staff(client, "admin"), json=hook))


async def test_delivery_and_cod_stay_inside_the_shop(client):
    owner, cashier, pp, sr = await staff(client, "owner"), await staff(client, "cashier"), await outlet(), await outlet("SR01")
    rival, rival_shop = await _rival(client, "012 180 003")
    order, sr_order = _order(pp), _order(sr)
    oid, sr_oid, term = str(order.id), str(sr_order.id), Terminal(id=uuid.uuid4(), outlet_id=pp.id, device_ref=f"POS-L-{uuid.uuid4().hex[:6]}", printer_profile="80MM")
    term_id = str(term.id)
    await _save(order, sr_order, term)
    rider = (await _get(client, owner, "/auth/me"))["id"]
    zone = {"outlet_id": str(pp.id), "code": "ZX", "name_en": "Zone X", "polygon": [[1, 1], [1, 2], [2, 2]], "fee": "1"}

    await _refused(client, rival, ("POST", "/delivery/zones", zone), ("POST", "/delivery/dispatches", {"order_id": oid}), ("POST", "/deliveries", {"order_id": oid}))
    await _refused(client, cashier, ("POST", "/delivery/dispatches", {"order_id": sr_oid}))  # an outlet duty stops at its outlet
    d = good(await client.post(f"{API}/delivery/dispatches", headers=cashier, json={"order_id": oid, "rider_id": rider, "cod_due": "9000"}), 201)["id"]
    hand = {"proof_ref": "photo://x", "cod_collected": "9000"}
    await _refused(client, rival,
        ("POST", f"/delivery/dispatches/{d}/reassign", {"rider_id": rider, "reason": "mine now"}), ("POST", f"/delivery/dispatches/{d}/handoff", hand),
        ("POST", f"/delivery/dispatches/{d}/fail", {"reason": "sabotage"}), ("POST", f"/deliveries/{d}/attempts", {"outcome": "DELIVERED", **hand}))
    cod = good(await client.post(f"{API}/delivery/dispatches/{d}/handoff", headers=owner, json=hand))["cod_entry_id"]

    shift = good(await client.post(f"{API}/shifts", headers=owner, json={"terminal_id": term_id, "currency": "KHR", "opening": "0"}))["id"]
    remit = {"shift_id": shift, "rider_id": rider, "entry_ids": [cod], "counted_amount": "9000"}
    await _refused(client, rival, ("POST", "/cod/remittances", remit))
    sr_cod = CodEntry(id=uuid.uuid4(), outlet_id=sr.id, order_id=uuid.UUID(sr_oid), rider_id=uuid.UUID(rider), due=Decimal(9000), collected=Decimal(9000), remitted=Decimal(0), currency="KHR", state="OPEN")
    sr_cod_id = str(sr_cod.id)
    await _save(sr_cod)
    await _refused(client, cashier, ("POST", "/cod/remittances", {**remit, "entry_ids": [sr_cod_id]}))
    good(await client.post(f"{API}/cod/remittances", headers=cashier, json=remit), 201)


async def test_settlements_and_journal_stay_inside_the_shop(client):
    owner, finance, pp, sr = await staff(client, "owner"), await staff(client, "finance"), await outlet(), await outlet("SR01")
    rival, rival_shop = await _rival(client, "012 180 004")
    sr_finance, _ = await new_staff(client, owner, pp.shop_id, "FINANCE", outlet_id=str(sr.id))

    def batch(shop, out=None):
        return {"shop_id": str(shop), "outlet_id": out and str(out.id), "batch_ref": f"B-{uuid.uuid4().hex[:6]}", "bank_credit": "10", "lines": [{"transfer_ref": "X", "gross": "10"}]}

    def entry(shop, out=None, prior=None):
        return {"shop_id": str(shop), "outlet_id": out and str(out.id), "prior_line_id": prior, "amount": "5", "source_ref": "ADJ", "description": "limits"}

    pp_batch = good(await client.post(f"{API}/settlements/import", headers=finance, json=batch(pp.shop_id, pp)), 201)["id"]
    sr_batch = good(await client.post(f"{API}/settlements/import", headers=sr_finance, json=batch(pp.shop_id, sr)), 201)["id"]
    pp_line = good(await client.post(f"{API}/journal/adjustments", headers=finance, json=entry(pp.shop_id, pp)), 201)["debit_id"]
    sr_line = good(await client.post(f"{API}/journal/adjustments", headers=sr_finance, json=entry(pp.shop_id, sr)), 201)["debit_id"]
    own_line = good(await client.post(f"{API}/journal/adjustments", headers=rival, json=entry(rival_shop)), 201)

    await _refused(client, rival,
        ("POST", "/settlements/import", batch(pp.shop_id)), ("POST", "/settlements/import", batch(rival_shop, pp)),
        ("POST", "/journal/adjustments", entry(pp.shop_id)), ("POST", "/journal/adjustments", entry(rival_shop, pp)), ("POST", "/journal/adjustments", entry(rival_shop, None, pp_line)))
    await _refused(client, sr_finance, ("POST", "/settlements/import", batch(pp.shop_id, pp)), ("POST", "/journal/adjustments", entry(pp.shop_id)))

    async def ids(who, path):
        d = await _get(client, who, path)
        return {x["id"] for x in (d["lines"] if path == "/journal" else d)}
    assert await ids(rival, "/settlements") == set()
    assert await ids(sr_finance, "/settlements") == {sr_batch}
    assert {pp_batch, sr_batch} <= await ids(finance, "/settlements")
    assert await ids(rival, "/journal") == {own_line["debit_id"], own_line["credit_id"]}
    assert sr_line in await ids(sr_finance, "/journal") and pp_line not in await ids(sr_finance, "/journal")
    both = await ids(finance, "/journal")
    assert {pp_line, sr_line} <= both and own_line["debit_id"] not in both
    assert (await _get(client, rival, "/journal"))["balanced"] is True


async def test_settlement_import_does_not_match_another_shops_payment(client):
    pp = await outlet()
    rival, rival_shop = await _rival(client, "012 180 005")
    order, ref = _order(pp), f"TRF-{uuid.uuid4().hex[:8]}"
    await _save(order)
    await _save(Payment(order_id=order.id, method="KHQR", provider_ref="sandbox:x", transfer_ref=ref, amount=Decimal(9000), currency="KHR", verified_at=clock.now(), status="APPLIED"))

    async def matched(who, shop):
        body = {"shop_id": str(shop), "batch_ref": f"B-{uuid.uuid4().hex[:6]}", "bank_credit": "9000", "lines": [{"transfer_ref": ref, "gross": "9000"}]}
        return good(await client.post(f"{API}/settlements/import", headers=who, json=body), 201)["matched_count"]
    assert await matched(rival, rival_shop) == 0
    assert await matched(await staff(client, "finance"), pp.shop_id) == 1


async def test_reports_cover_the_callers_shops_only(client):
    owner, finance, pp, sr = await staff(client, "owner"), await staff(client, "finance"), await outlet(), await outlet("SR01")
    rival, _ = await _rival(client, "012 180 006")
    sr_finance, grant = await new_staff(client, owner, pp.shop_id, "FINANCE", outlet_id=str(sr.id))

    # One row for every report, at PP01
    sku = (await new_item(client, stock=50))["sku_id"]
    await place(client, [(sku, 1)])
    await place(client, [((await new_item(client, stock=1))["sku_id"], 1)])  # sold out
    b = await _receivable(client, owner, pp, sku)
    good(await client.post(f"{API}/business/purchase-orders/{b['po']['id']}/approve", headers=finance, json={"revision_hash": b["po"]["revision_hash"]}))
    good(await client.post(f"{API}/business/purchase-orders/{b['po']['id']}/fulfill", headers=owner))
    buyer, _ = await phone_buyer(client, "012 180 007")
    good(await client.post(f"{API}/wallets", headers=buyer, json={"shop_id": str(pp.shop_id)}), 201)
    order = _order(pp)
    oid = order.id
    await _save(order)
    await _save(CodEntry(outlet_id=pp.id, order_id=oid, rider_id=uuid.UUID((await _get(client, owner, "/auth/me"))["id"]), due=Decimal(1), collected=Decimal(1), remitted=Decimal(0), currency="KHR", state="OPEN"))
    good(await client.post(f"{API}/telegram/notify-order", headers=owner, json={"binding_id": await _binding(client, owner, pp.shop_id, pp.id), "order_id": str(oid), "status": "READY"}))

    async def run(who, kind, **body):
        return await client.post(f"{API}/reports", headers=who, json={"report_type": kind, **body})
    admin = await staff(client, "admin")
    for kind in REPORTS:
        assert good(await run(finance, kind))["row_count"] > 0, kind
        assert good(await run(finance, kind, outlet_id=str(pp.id)))["row_count"] > 0, kind
        assert good(await run(rival, kind))["row_count"] == 0, kind
        assert good(await run(admin, kind))["row_count"] == 0, kind  # SRS 2.2: a platform admin holds no shop duty
        for scope in ({"shop_id": str(pp.shop_id)}, {"outlet_id": str(pp.id)}):
            assert (await run(rival, kind, **scope)).status_code == 404, kind
        assert (await run(sr_finance, kind, outlet_id=str(pp.id))).status_code == 404, kind
    assert str(oid) in [x[1] for x in good(await run(finance, "SETTLEMENT_RECON"))["rows"]]
    assert str(oid) not in [x[1] for x in good(await run(sr_finance, "SETTLEMENT_RECON"))["rows"]]
    for kind in ("RECEIVABLE_AGING", "REWARDS_LIABILITY", "TELEGRAM_DELIVERY"):  # shop-wide or PP01 records only
        assert good(await run(sr_finance, kind))["row_count"] == 0, kind
    zones = good(await run(sr_finance, "ZONE_PERFORMANCE"))["rows"]
    assert [z[0] for z in zones] == ["SR-Z1"]

    # Downloads: only the person who ran it, and only while the duty lasts
    mine = good(await run(sr_finance, "ZONE_PERFORMANCE"))["id"]
    for who in (rival, finance):
        assert (await client.get(f"{API}/reports/{mine}/download", headers=who)).status_code == 404
    assert (await client.get(f"{API}/reports/{mine}/download", headers=sr_finance)).status_code == 200
    async with AsyncSessionLocal() as db:
        g = await db.get(Grant, uuid.UUID(grant["id"]))
        g.end_at = clock.now() - timedelta(seconds=1)
        await db.commit()
    assert (await client.get(f"{API}/reports/{mine}/download", headers=sr_finance)).status_code == 403


async def test_a_finance_duty_does_not_open_reports_for_another_role(client):
    """The report scope comes from the duty, but the screen still depends on the user's own role."""
    owner, pp = await staff(client, "owner"), await outlet()
    h, _ = await new_staff(client, owner, pp.shop_id, "CASHIER")
    me = (await _get(client, h, "/auth/me"))["id"]
    await _save(Grant(user_id=uuid.UUID(me), shop_id=pp.shop_id, role="FINANCE", start_at=clock.now() - timedelta(minutes=1)))
    assert (await client.get(f"{API}/reports", headers=h)).status_code == 403
