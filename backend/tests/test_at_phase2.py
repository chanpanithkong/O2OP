"""Phase 2 SRS Acceptance Tests: M06 Delivery, M08 B2B, M15 COD & Settlements, M16 Loyalty, M17 Telegram, M18 Reports."""
from decimal import Decimal
import uuid
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.models.catalog import Sku
from app.models.merchant import Outlet, Shop
from app.models.orders import Order
from app.models.money import Shift, Terminal
from app.services import clock


async def _login(client: AsyncClient, username: str, password: str) -> dict:
    r = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


@pytest.mark.asyncio
async def test_m06_delivery_zones_and_quotes(client: AsyncClient):
    """FR-042..FR-046, BR-06A, BR-06B: Pickup free, Z1=3000, Z2=5000, unsupported->pickup fallback, distance 4200m=3500."""
    async with AsyncSessionLocal() as db_session:
        pp = (await db_session.execute(select(Outlet).where(Outlet.code == "PP01"))).scalar_one()

    # FR-042: Pickup quote has zero delivery fee
    r = await client.post("/api/v1/delivery/quotes", json={"outlet_id": str(pp.id), "mode": "PICKUP", "merchandise_subtotal": "18000"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["fee"] == "0"

    # FR-044: Z1 pin -> KHR 3,000
    r = await client.post("/api/v1/delivery/quotes", json={"outlet_id": str(pp.id), "mode": "DELIVERY", "latitude": 11.565, "longitude": 104.925, "landmark": "Near Wat Phnom", "merchandise_subtotal": "18000"})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["eligible"] is True
    assert d["zone_code"] == "Z1"
    assert d["fee"] == "3000"
    assert d["total_with_delivery"] == "21000"

    # FR-045: Moving pin to Z2 changes fee to KHR 5,000 (total 23,000)
    r = await client.post("/api/v1/delivery/quotes", json={"outlet_id": str(pp.id), "mode": "DELIVERY", "latitude": 11.540, "longitude": 104.910, "merchandise_subtotal": "18000"})
    assert r.status_code == 200
    d2 = r.json()["data"]
    assert d2["eligible"] is True
    assert d2["zone_code"] == "Z2"
    assert d2["fee"] == "5000"
    assert d2["total_with_delivery"] == "23000"

    # FR-044: Outside coverage offers PICKUP fallback
    r = await client.post("/api/v1/delivery/quotes", json={"outlet_id": str(pp.id), "mode": "DELIVERY", "latitude": 12.9, "longitude": 105.9})
    assert r.status_code == 200
    assert r.json()["data"]["eligible"] is False
    assert r.json()["data"]["fallback_mode"] == "PICKUP"

    # BR-06B: Distance fixture at 4,200m costs KHR 3,500
    r = await client.post("/api/v1/delivery/quotes", json={"outlet_id": str(pp.id), "mode": "DELIVERY", "distance_m": 4200})
    assert r.status_code == 200
    assert r.json()["data"]["fee"] == "3500"


@pytest.mark.asyncio
async def test_m08_b2b_purchasing_credit_and_statements(client: AsyncClient):
    """FR-049..FR-052, FR-131, FR-132: Restricted contract price, case-to-unit conversion, approval ceiling, credit serialization, receivable & statement."""
    owner_h = await _login(client, "owner", "Owner@2026!")
    finance_h = await _login(client, "finance", "Finance@2026!")
    async with AsyncSessionLocal() as db_session:
        shop = (await db_session.execute(select(Shop).where(Shop.slug == "chan-cafe"))).scalar_one()
        pp = (await db_session.execute(select(Outlet).where(Outlet.code == "PP01"))).scalar_one()
        sku = (await db_session.execute(select(Sku).where(Sku.code == "W1"))).scalar_one()  # 120 in stock

    # Create B2B account with USD 200 credit limit
    r = await client.post("/api/v1/business/accounts", headers=owner_h, json={
        "shop_id": str(shop.id), "company_name": "Angkor Office Ltd", "credit_limit": "200", "currency": "USD", "terms_days": 30,
    })
    assert r.status_code == 201, r.text
    acc_id = r.json()["data"]["id"]

    # Add requester with USD 100 personal ceiling
    r = await client.post(f"/api/v1/business/accounts/{acc_id}/members", headers=owner_h, json={
        "identity_ref": "buyer:req1", "full_name": "Req One", "duty": "REQUESTER", "spend_limit": "100",
    })
    assert r.status_code == 201

    # Add contract price: min 1 case, 6 units/case, $2.00/unit ($12/case)
    r = await client.post(f"/api/v1/business/accounts/{acc_id}/contract-prices", headers=owner_h, json={
        "sku_id": str(sku.id), "min_cases": 1, "units_per_case": 6, "unit_price": "2.00", "currency": "USD",
    })
    assert r.status_code == 201

    # FR-050 / BR-08B: 25 cases x 6 = 150 units > 120 ATP -> conflict
    r = await client.post("/api/v1/business/purchase-orders", headers=owner_h, json={
        "account_id": acc_id, "outlet_id": str(pp.id), "po_number": "PO-OVER-STOCK",
        "requester_ref": "buyer:req1", "lines": [{"sku_id": str(sku.id), "cases": 25}],
    })
    assert r.status_code == 409

    # FR-051: 10 cases x 6 = 60 units x $2 = $120 > $100 personal ceiling -> PENDING_APPROVAL
    r = await client.post("/api/v1/business/purchase-orders", headers=owner_h, json={
        "account_id": acc_id, "outlet_id": str(pp.id), "po_number": "PO-2026-001",
        "requester_ref": "buyer:req1", "lines": [{"sku_id": str(sku.id), "cases": 10}],
    })
    assert r.status_code == 201, r.text
    po = r.json()["data"]
    assert po["state"] == "PENDING_APPROVAL"
    assert po["total_amount"] == "120.00"

    # Self-approval rejected
    r = await client.post(f"/api/v1/business/purchase-orders/{po['id']}/approve", headers=owner_h, json={
        "approver_ref": "buyer:req1", "revision_hash": po["revision_hash"],
    })
    assert r.status_code == 403

    # Independent approver approves -> credit_used becomes $120, available $80
    r = await client.post(f"/api/v1/business/purchase-orders/{po['id']}/approve", headers=finance_h, json={
        "approver_ref": "buyer:approver2", "revision_hash": po["revision_hash"],
    })
    assert r.status_code == 200, r.text
    assert r.json()["data"]["credit_used"] == "120.00"

    # FR-052: Another $96 PO (8 cases) exceeds remaining $80 credit -> rejected at approval
    r = await client.post("/api/v1/business/purchase-orders", headers=owner_h, json={
        "account_id": acc_id, "outlet_id": str(pp.id), "po_number": "PO-2026-002",
        "requester_ref": "buyer:req1", "lines": [{"sku_id": str(sku.id), "cases": 8}],
    })
    assert r.status_code == 201
    po2 = r.json()["data"]
    r = await client.post(f"/api/v1/business/purchase-orders/{po2['id']}/approve", headers=finance_h, json={
        "approver_ref": "buyer:approver2", "revision_hash": po2["revision_hash"],
    })
    assert r.status_code == 409

    # FR-131: Fulfill PO-1 -> Receivable $120 without double counting credit
    r = await client.post(f"/api/v1/business/purchase-orders/{po['id']}/fulfill", headers=owner_h)
    assert r.status_code == 200, r.text
    rec_id = r.json()["data"]["receivable_id"]
    assert r.json()["data"]["credit_used"] == "120.00"

    # FR-132: Partial allocation $70 -> remaining $50, statement closing $50
    r = await client.post(f"/api/v1/receivables/{rec_id}/allocations", headers=finance_h, json={
        "receipt_ref": "BANK-TRF-001", "amount": "70.00",
    })
    assert r.status_code == 201, r.text
    assert r.json()["data"]["remaining"] == "50.00"

    r = await client.get(f"/api/v1/business/accounts/{acc_id}/statement", headers=finance_h)
    assert r.status_code == 200
    st = r.json()["data"]
    assert st["billed_total"] == "120.00"
    assert st["paid_total"] == "70.00"
    assert st["closing_balance"] == "50.00"


@pytest.mark.asyncio
async def test_m15_cod_settlements_and_journal(client: AsyncClient):
    """FR-103, FR-104, FR-107, FR-136: Rider COD remittance retains shortage, settlement reconciliation, balanced journal."""
    owner_h = await _login(client, "owner", "Owner@2026!")
    finance_h = await _login(client, "finance", "Finance@2026!")
    async with AsyncSessionLocal() as db_session:
        shop = (await db_session.execute(select(Shop).where(Shop.slug == "chan-cafe"))).scalar_one()
        pp = (await db_session.execute(select(Outlet).where(Outlet.code == "PP01"))).scalar_one()
        term = Terminal(id=uuid.uuid4(), outlet_id=pp.id, device_ref=f"POS-COD-{uuid.uuid4().hex[:6]}", printer_profile="80MM")
        db_session.add(term)
        await db_session.commit()

    # Open a KHR shift for remittance
    r = await client.post("/api/v1/shifts", headers=owner_h, json={"terminal_id": str(term.id), "currency": "KHR", "opening": "100000"})
    assert r.status_code in (200, 201), r.text
    shift_id = r.json()["data"]["id"]

    # Create a dummy order and delivery dispatch with KHR 21,000 COD
    ord_row = Order(
        id=uuid.uuid4(), shop_id=shop.id, outlet_id=pp.id, public_no=f"PP01-COD-{uuid.uuid4().hex[:6]}",
        buyer_ref="guest:cod", source="WEB", mode="DELIVERY", currency="KHR", tender="CASH",
        gross=Decimal("21000"), discount=Decimal(0), tax=Decimal(0), total=Decimal("21000"),
        pay_state="DUE_AT_COUNTER", fulfillment="READY", placed_at=clock.now(),
    )
    async with AsyncSessionLocal() as db_session:
        db_session.add(ord_row)
        await db_session.commit()

    me = (await client.get("/api/v1/auth/me", headers=owner_h)).json()["data"]
    rider_id = me["id"]

    r = await client.post("/api/v1/delivery/dispatches", headers=owner_h, json={"order_id": str(ord_row.id), "rider_id": rider_id, "cod_due": "21000"})
    assert r.status_code == 201, r.text
    disp_id = r.json()["data"]["id"]

    r = await client.post(f"/api/v1/delivery/dispatches/{disp_id}/handoff", headers=owner_h, json={"proof_ref": "photo://proof1.jpg", "cod_collected": "21000"})
    assert r.status_code == 200, r.text
    cod_id = r.json()["data"]["cod_entry_id"]

    # FR-104 / BR-15B: Remit KHR 20,000 -> leaves KHR 1,000 shortage
    r = await client.post("/api/v1/cod/remittances", headers=owner_h, json={
        "shift_id": shift_id, "rider_id": rider_id, "entry_ids": [cod_id], "counted_amount": "20000",
    })
    assert r.status_code == 201, r.text
    assert r.json()["data"]["shortage"] == "1000"

    # FR-107: Settlement reconciliation 50,000 - 2,000 - 500 = 47,500
    r = await client.post("/api/v1/settlements/import", headers=finance_h, json={
        "shop_id": str(shop.id), "provider": "bakong", "batch_ref": f"BATCH-{uuid.uuid4().hex[:6]}",
        "currency": "KHR", "bank_credit": "47500",
        "lines": [{"transfer_ref": "TRF-001", "gross": "50000", "refund": "2000", "fee": "500"}],
    })
    assert r.status_code == 201, r.text
    assert r.json()["data"]["expected_credit"] == "47500"
    assert r.json()["data"]["variance"] == "0"

    # FR-136: Journal trial balance is balanced
    r = await client.get("/api/v1/journal", headers=finance_h)
    assert r.status_code == 200
    assert r.json()["data"]["balanced"] is True


@pytest.mark.asyncio
async def test_m16_loyalty_wallets_claims_and_vouchers(client: AsyncClient):
    """FR-109..FR-116: Wallet earn (18000->18 pts), refund reversal (3000->15 pts), point hold, receipt claim single owner, voucher quota & release."""
    owner_h = await _login(client, "owner", "Owner@2026!")
    async with AsyncSessionLocal() as db_session:
        shop = (await db_session.execute(select(Shop).where(Shop.slug == "chan-cafe"))).scalar_one()
        pp = (await db_session.execute(select(Outlet).where(Outlet.code == "PP01"))).scalar_one()

    # Bind wallet
    r = await client.post("/api/v1/wallets", json={"shop_id": str(shop.id), "buyer_ref": "buyer:loyal1", "consent": True})
    assert r.status_code == 201
    wid = r.json()["data"]["id"]

    # Paid & completed order
    ord_row = Order(
        id=uuid.uuid4(), shop_id=shop.id, outlet_id=pp.id, public_no=f"PP01-LOY-{uuid.uuid4().hex[:6]}",
        buyer_ref="buyer:loyal1", source="WEB", mode="PICKUP", currency="KHR", tender="KHQR",
        gross=Decimal("18000"), discount=Decimal(0), tax=Decimal(0), total=Decimal("18000"),
        pay_state="VERIFIED", fulfillment="COMPLETED", placed_at=clock.now(),
    )
    async with AsyncSessionLocal() as db_session:
        db_session.add(ord_row)
        await db_session.commit()

    # FR-111: Earn 18 points
    r = await client.post(f"/api/v1/wallets/{wid}/earn", headers=owner_h, json={"order_id": str(ord_row.id), "eligible_merchandise": "18000"})
    assert r.status_code == 200
    assert r.json()["data"]["earned"] == 18

    # FR-112: Refund KHR 3,000 reverses 3 points -> 15 remaining
    r = await client.post(f"/api/v1/wallets/{wid}/reverse", headers=owner_h, json={"order_id": str(ord_row.id), "refunded_eligible_amount": "3000", "event_key": f"rev:{ord_row.id}"})
    assert r.status_code == 200
    assert r.json()["data"]["wallet"]["available"] == 15

    # FR-113: Hold 10 points succeeds; second hold of 10 points conflicts (only 5 left)
    r = await client.post(f"/api/v1/wallets/{wid}/hold", json={"points": 10, "event_key": f"hold1:{wid}"})
    assert r.status_code == 200
    r = await client.post(f"/api/v1/wallets/{wid}/hold", json={"points": 10, "event_key": f"hold2:{wid}"})
    assert r.status_code == 409

    # FR-110: Single-owner guest receipt claim
    r = await client.post("/api/v1/receipt-claims", headers=owner_h, json={"shop_id": str(shop.id), "order_id": str(ord_row.id), "eligible_amount": "12000"})
    assert r.status_code == 201
    code = r.json()["data"]["claim_code"]
    r = await client.post("/api/v1/receipt-claims/redeem", json={"claim_code": code, "buyer_ref": "buyer:winner"})
    assert r.status_code == 200
    r = await client.post("/api/v1/receipt-claims/redeem", json={"claim_code": code, "buyer_ref": "buyer:loser"})
    assert r.status_code == 409

    # FR-114..FR-116: Voucher validation, exclusive check, last-use reserve & release
    r = await client.post("/api/v1/vouchers", headers=owner_h, json={
        "shop_id": str(shop.id), "code": "LASTONE", "title_en": "Last Use Promo", "discount_value": "2000",
        "min_order_amount": "10000", "max_uses": 1, "exclude_delivery": True, "exclusive": True,
    })
    assert r.status_code == 201
    vid = r.json()["data"]["id"]

    r = await client.post("/api/v1/vouchers/validate", json={"shop_id": str(shop.id), "code": "LASTONE", "merchandise_subtotal": "15000", "other_voucher_codes": ["OTHER"]})
    assert r.json()["data"]["eligible"] is False
    assert r.json()["data"]["reason"] == "EXCLUSIVE_NO_STACKING"

    r = await client.post(f"/api/v1/vouchers/{vid}/reserve", json={"order_id": str(ord_row.id), "buyer_ref": "buyer:1", "discount_amount": "2000"})
    assert r.status_code == 200
    red_id = r.json()["data"]["redemption_id"]
    # Second reservation fails because max_uses=1
    r = await client.post(f"/api/v1/vouchers/{vid}/reserve", json={"order_id": str(uuid.uuid4()), "buyer_ref": "buyer:2", "discount_amount": "2000"})
    assert r.status_code == 409
    # Release restores the 1 use
    r = await client.post(f"/api/v1/vouchers/redemptions/{red_id}/release")
    assert r.status_code == 200
    assert r.json()["data"]["remaining_uses"] == 1


@pytest.mark.asyncio
async def test_m17_telegram_and_m18_reports_and_storefront(client: AsyncClient):
    """FR-117..FR-135 + GET /public/storefront + GET /dashboard/summary?period=7D."""
    owner_h = await _login(client, "owner", "Owner@2026!")
    finance_h = await _login(client, "finance", "Finance@2026!")
    admin_h = await _login(client, "admin", "Admin@2026!")
    async with AsyncSessionLocal() as db_session:
        shop = (await db_session.execute(select(Shop).where(Shop.slug == "chan-cafe"))).scalar_one()
        pp = (await db_session.execute(select(Outlet).where(Outlet.code == "PP01"))).scalar_one()

    # M17: Binding challenge + verification
    r = await client.post("/api/v1/telegram/bindings/challenge", headers=owner_h, json={"shop_id": str(shop.id), "outlet_id": str(pp.id), "purpose": "STAFF_GROUP"})
    assert r.status_code == 201
    tok = r.json()["data"]["challenge_token"]
    r = await client.post("/api/v1/telegram/bindings", json={"challenge_token": tok, "chat_id": "-100999888"})
    assert r.status_code == 200
    assert r.json()["data"]["verified"] is True

    # M17: Webhook secret + deduplication (BR-17B)
    sec = get_settings().TELEGRAM_WEBHOOK_SECRET
    r = await client.post("/api/v1/webhooks/telegram", json={"update_id": 9001}, headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"})
    assert r.status_code == 401
    r1 = await client.post("/api/v1/webhooks/telegram", json={"update_id": 9001}, headers={"X-Telegram-Bot-Api-Secret-Token": sec})
    assert r1.status_code == 200 and r1.json()["data"]["deduplicated"] is False
    r2 = await client.post("/api/v1/webhooks/telegram", json={"update_id": 9001}, headers={"X-Telegram-Bot-Api-Secret-Token": sec})
    assert r2.status_code == 200 and r2.json()["data"]["deduplicated"] is True

    # M18: Report creation + UTF-8 CSV download
    r = await client.post("/api/v1/reports", headers=finance_h, json={"report_type": "SALES_BY_CHANNEL", "outlet_id": str(pp.id), "format": "csv"})
    assert r.status_code == 202, r.text
    run_id = r.json()["data"]["id"]
    dl = await client.get(f"/api/v1/reports/{run_id}/download?format=csv", headers=finance_h)
    assert dl.status_code == 200
    assert "text/csv" in dl.headers["content-type"]

    # Public storefront zero-PII aggregation
    sf = await client.get("/api/v1/public/storefront")
    assert sf.status_code == 200
    assert len(sf.json()["data"]["shops"]) >= 1
    assert len(sf.json()["data"]["offers"]) >= 1

    # Period-filtered dashboard summary & system health
    dash = await client.get("/api/v1/dashboard/summary?period=7D", headers=owner_h)
    assert dash.status_code == 200
    assert len(dash.json()["data"]["series"]) == 7

    health = await client.get("/api/v1/system/health", headers=admin_h)
    assert health.status_code == 200
    assert health.json()["data"]["status"] == "HEALTHY"


@pytest.mark.asyncio
async def test_m11_exact_srs_delivery_and_courier_webhook(client: AsyncClient):
    """API-030, API-031, API-032: Exact SRS /deliveries, /deliveries/{id}/attempts, and authenticated /webhooks/courier."""
    owner_h = await _login(client, "owner", "Owner@2026!")
    async with AsyncSessionLocal() as db_session:
        shop = (await db_session.execute(select(Shop).where(Shop.slug == "chan-cafe"))).scalar_one()
        pp = (await db_session.execute(select(Outlet).where(Outlet.code == "PP01"))).scalar_one()
        ord_row = Order(
            id=uuid.uuid4(), shop_id=shop.id, outlet_id=pp.id, public_no=f"PP01-DEL-{uuid.uuid4().hex[:6]}",
            buyer_ref="guest:del", source="WEB", mode="DELIVERY", currency="KHR", tender="CASH",
            gross=Decimal("15000"), discount=Decimal(0), tax=Decimal(0), total=Decimal("15000"),
            pay_state="DUE_AT_COUNTER", fulfillment="READY", placed_at=clock.now(),
        )
        db_session.add(ord_row)
        await db_session.commit()

    # API-030: POST /deliveries
    job_key = f"EXT-JOB-{uuid.uuid4().hex[:8]}"
    r = await client.post("/api/v1/deliveries", headers=owner_h, json={
        "order_id": str(ord_row.id), "provider": "EXTERNAL", "external_job_key": job_key, "cod_due": "15000",
    })
    assert r.status_code == 201, r.text
    disp_id = r.json()["data"]["id"]

    # API-032: POST /webhooks/courier (secret check + deduplication)
    sec = get_settings().PAYMENT_CALLBACK_KEY
    r = await client.post("/api/v1/webhooks/courier", json={"event_id": "evt-1", "external_job_key": job_key, "status": "IN_TRANSIT"}, headers={"X-Courier-Webhook-Secret": "bad"})
    assert r.status_code == 401
    r1 = await client.post("/api/v1/webhooks/courier", json={"event_id": "evt-1", "external_job_key": job_key, "status": "IN_TRANSIT"}, headers={"X-Courier-Webhook-Secret": sec})
    assert r1.status_code == 200 and r1.json()["data"]["deduplicated"] is False and r1.json()["data"]["state"] == "IN_TRANSIT"
    r2 = await client.post("/api/v1/webhooks/courier", json={"event_id": "evt-1", "external_job_key": job_key, "status": "IN_TRANSIT"}, headers={"X-Courier-Webhook-Secret": sec})
    assert r2.status_code == 200 and r2.json()["data"]["deduplicated"] is True

    # API-031: POST /deliveries/{id}/attempts
    r = await client.post(f"/api/v1/deliveries/{disp_id}/attempts", headers=owner_h, json={
        "outcome": "DELIVERED", "proof_ref": "photo://pod-123.jpg", "cod_collected": "15000",
    })
    assert r.status_code == 200, r.text
    assert r.json()["data"]["state"] == "DELIVERED"


@pytest.mark.asyncio
async def test_partner_integrations_config_and_health(client: AsyncClient):
    """Verify encrypted Partner Integrations GET/PATCH/TEST endpoints never leak plaintext secrets."""
    admin_h = await _login(client, "admin", "Admin@2026!")

    r = await client.get("/api/v1/settings/integrations", headers=admin_h)
    assert r.status_code == 200, r.text
    assert "khqr" in r.json()["data"] and "telegram" in r.json()["data"]

    r = await client.patch("/api/v1/settings/integrations", headers=admin_h, json={
        "khqr_provider": "aba_payway",
        "khqr_merchant_id": "MERCH-KH-01",
        "khqr_callback_key": "super_secret_payway_key_999",
        "sms_provider": "plasgate",
        "sms_api_key": "plasgate_api_secret_888",
        "telegram_bot_username": "@kampushop_prod_bot",
        "telegram_bot_token": "123456:ABC-DEF-BOT-TOKEN",
    })
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["khqr"]["status"] == "CONFIGURED"
    assert "super_secret_payway_key_999" not in str(d)
    assert d["sms"]["status"] == "CONFIGURED"
    assert "plasgate_api_secret_888" not in str(d)
    assert d["telegram"]["status"] == "CONFIGURED"
    assert d["telegram"]["bot_username"] == "kampushop_prod_bot"
    assert "123456:ABC-DEF-BOT-TOKEN" not in str(d)

    for partner in ("khqr", "sms", "telegram", "courier"):
        t = await client.post("/api/v1/settings/integrations/test", headers=admin_h, json={"partner": partner})
        assert t.status_code == 200, t.text
        assert t.json()["data"]["ok"] is True


@pytest.mark.asyncio
async def test_customer_self_service_portal(client: AsyncClient):
    """Customer Self-Service Portal (/account): overview, save & delete delivery addresses."""
    buyer = f"buyer:portal-{uuid.uuid4().hex[:6]}"
    r = await client.post("/api/v1/customer/addresses", json={
        "buyer_ref": buyer, "latitude": 11.565, "longitude": 104.925, "landmark": "Wat Phnom Gate 2", "contact_phone": "+85512999888",
    })
    assert r.status_code == 201, r.text
    addr_id = r.json()["data"]["id"]

    ov = await client.get(f"/api/v1/customer/overview?buyer_ref={buyer}")
    assert ov.status_code == 200, ov.text
    assert len(ov.json()["data"]["addresses"]) == 1
    assert ov.json()["data"]["addresses"][0]["landmark"] == "Wat Phnom Gate 2"

    dl = await client.delete(f"/api/v1/customer/addresses/{addr_id}?buyer_ref={buyer}")
    assert dl.status_code == 200
    assert dl.json()["data"]["deleted"] is True


@pytest.mark.asyncio
async def test_multi_merchant_discovery_and_reviews(client: AsyncClient):
    """Multi-merchant discovery filters (khan/category/q) + verified reviews & merchant owner reply."""
    owner_h = await _login(client, "owner", "Owner@2026!")
    async with AsyncSessionLocal() as db_session:
        shop = (await db_session.execute(select(Shop).where(Shop.slug == "chan-cafe"))).scalar_one()

    # Discovery filters
    sf = await client.get("/api/v1/public/storefront?khan=Daun+Penh&category=Drinks")
    assert sf.status_code == 200, sf.text
    d = sf.json()["data"]
    assert len(d["shops"]) >= 1
    assert "Daun Penh" in d["filters"]["khans"]
    assert all(t["category"] == "Drinks" for t in d["trending"])

    # Create review & owner reply
    r = await client.post("/api/v1/reviews", json={
        "shop_id": str(shop.id), "buyer_ref": "buyer:rev1", "buyer_name": "Vanna", "rating": 5, "comment": "Super fast delivery!",
    })
    assert r.status_code == 201, r.text
    rev_id = r.json()["data"]["id"]

    rep = await client.post(f"/api/v1/reviews/{rev_id}/reply", headers=owner_h, json={"reply_text": "Thank you for visiting Chan Cafe!"})
    assert rep.status_code == 200, rep.text

    lst = await client.get(f"/api/v1/reviews?shop_id={shop.id}")
    assert lst.status_code == 200
    assert lst.json()["data"]["review_count"] >= 1
    assert lst.json()["data"]["rating_avg"] >= 4.0


@pytest.mark.asyncio
async def test_scheduled_promotions_and_bundles(client: AsyncClient):
    """Scheduled promotions & combo bundle deals: create, toggle, and public storefront exposure."""
    owner_h = await _login(client, "owner", "Owner@2026!")
    async with AsyncSessionLocal() as db_session:
        shop = (await db_session.execute(select(Shop).where(Shop.slug == "chan-cafe"))).scalar_one()

    r = await client.post("/api/v1/promotions/bundles", headers=owner_h, json={
        "shop_id": str(shop.id), "code": "LUNCH-SET", "title_en": "Lok Lak + Water Set",
        "items_summary": "1x Beef Lok Lak + 1x Water", "bundle_price": "18000", "regular_price": "19500",
        "start_hour": 11, "end_hour": 14,
    })
    assert r.status_code == 201, r.text
    bid = r.json()["data"]["id"]
    assert r.json()["data"]["savings"] == "1500"

    sf = await client.get("/api/v1/public/storefront")
    assert sf.status_code == 200
    assert any(b["code"] == "LUNCH-SET" for b in sf.json()["data"]["bundles"])

    tg = await client.patch(f"/api/v1/promotions/bundles/{bid}/toggle", headers=owner_h)
    assert tg.status_code == 200 and tg.json()["data"]["active"] is False
