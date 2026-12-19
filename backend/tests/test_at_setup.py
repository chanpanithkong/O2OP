"""SRS acceptance tests, M01-M04: identity, merchant setup, catalog and QR entry."""
import asyncio
from datetime import timedelta
import hashlib
import hmac
import io
import json
import uuid
from urllib.parse import urlencode

import pytest
from PIL import Image
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.models.auth import AuditLog, User
from app.models.catalog import Product
from app.models.identity import Identity
from app.models.money import Intent
from app.services import clock
from tests.helpers import API, act, balance, cart, checkout, code, good, guest, key, new_item, one, outlet, place, qr_token, quote, receipt, staff, table

pytestmark = pytest.mark.asyncio
ALL_DAY = {d: ["00:00", "24:00"] for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}


async def otp(client, phone, purpose="LOGIN"):
    return good(await client.post(f"{API}/auth/otp", json={"phone": phone, "purpose": purpose}), 202)


async def verify(client, c):
    return await client.post(f"{API}/auth/verify", json={"challenge_id": c["challenge_id"], "code": c["dev_code"]})


async def phone_buyer(client, phone):
    d = good(await verify(client, await otp(client, phone)))
    return {"Authorization": f"Bearer {d['access_token']}"}, d


def launch(user_id: int, token: str, age: int = 0) -> str:
    f = {"auth_date": str(int(clock.now().timestamp()) - age), "query_id": uuid.uuid4().hex, "user": json.dumps({"id": user_id, "first_name": "Dara", "username": "dara"})}
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    f["hash"] = hmac.new(secret, "\n".join(f"{k}={f[k]}" for k in sorted(f)).encode(), hashlib.sha256).hexdigest()
    return urlencode(f)


@pytest.fixture
def bot(monkeypatch):
    monkeypatch.setattr(get_settings(), "TELEGRAM_BOT_TOKEN", "123:test-bot")
    return "123:test-bot"


def photo(color="red", fmt="JPEG") -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (40, 30), color).save(b, fmt)
    return b.getvalue()


async def new_owner(client, phone: str) -> tuple[dict, str]:
    c = await otp(client, phone, "OWNER_SIGNUP")
    name = f"own{uuid.uuid4().hex[:8]}"
    good(await client.post(f"{API}/auth/register-owner", json={"challenge_id": c["challenge_id"], "code": c["dev_code"], "username": name, "email": f"{name}@example.com", "password": "Strong@2026!", "full_name_en": "New Owner"}), 201)
    return await staff(client, name, "Strong@2026!"), name


async def new_shop(client, h: dict, vertical: str = "CAFE") -> dict:
    m = good(await client.post(f"{API}/merchants", headers=h, json={"legal_name": "Test Trading", "display_name_km": "តេស្ត", "display_name_en": "Test", "contact_phone": "012333444", "vertical": vertical}))
    m = good(await client.post(f"{API}/merchants/{m['id']}/submit", headers=h))
    m = good(await client.post(f"{API}/merchants/{m['id']}/decision", headers=await staff(client, "admin"), json={"version": m["version"], "decision": "APPROVE", "reason": "papers fine"}))
    s = good(await client.post(f"{API}/shops", headers=h, json={"merchant_id": m["id"], "slug": f"shop-{uuid.uuid4().hex[:8]}", "name_km": "តេស្ត", "name_en": "Test"}))
    return {"merchant": m, "shop": s}


async def new_staff(client, h: dict, shop_id, role: str, **extra) -> tuple[dict, dict]:
    name = f"st{uuid.uuid4().hex[:8]}"
    g = good(await client.post(f"{API}/shops/{shop_id}/staff", headers=h, json={"username": name, "email": f"{name}@example.com", "password": "Strong@2026!", "full_name_en": "Test Staff", "phone": "012345678", "role": role, **extra}), 201)
    return await staff(client, name, "Strong@2026!"), g


# ------------------------------------------------------------------------------------------------ M01
async def test_at001_one_identity_per_phone(client):
    _, a = await phone_buyer(client, "012 100 001")
    _, b = await phone_buyer(client, "+85512100001")
    assert a["subject_id"] == b["subject_id"] and a["session_id"] != b["session_id"]


async def test_at002_otp_limit_expiry_and_single_use(client):
    codes = [await otp(client, "012100002") for _ in range(3)]
    r = await client.post(f"{API}/auth/otp", json={"phone": "012100002"})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    good(await verify(client, codes[0]))
    assert (await verify(client, codes[0])).status_code == 401  # used once
    clock.shift(180)
    assert (await verify(client, codes[1])).status_code == 401


async def test_at002_wrong_codes_lock_and_purpose_is_bound(client):
    c = await otp(client, "012100003")
    wrong = {**c, "dev_code": "000000" if c["dev_code"] != "000000" else "111111"}
    for _ in range(5):
        assert (await verify(client, wrong)).status_code == 401
    assert code(await verify(client, c)) == "CODE_LOCKED"
    assert (await verify(client, await otp(client, "012100003", "LINK"))).status_code == 401
    assert (await client.post(f"{API}/auth/otp", json={"phone": "555"})).status_code == 422


async def test_at002_code_is_never_shown_outside_development(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "ENVIRONMENT", "production")
    assert (await client.post(f"{API}/auth/otp", json={"phone": "012100009"})).status_code == 503
    monkeypatch.setattr(get_settings(), "SMS_PROVIDER", "vendor")
    r = await client.post(f"{API}/auth/otp", json={"phone": "012100009"})
    assert r.status_code == 503 or "dev_code" not in r.json()["data"]


async def test_at003_telegram_launch(client, bot):
    fine = launch(7001, bot)
    a = good(await client.post(f"{API}/auth/telegram", json={"init_data": fine}))
    assert good(await client.post(f"{API}/auth/telegram", json={"init_data": fine}))["session_id"] == a["session_id"]
    assert (await client.post(f"{API}/auth/telegram", json={"init_data": fine.replace("Dara", "Vuth")})).status_code == 401
    assert code(await client.post(f"{API}/auth/telegram", json={"init_data": launch(7002, bot, age=301)})) == "LAUNCH_EXPIRED"


async def test_at004_linking_needs_both_proofs(client, bot):
    tg = good(await client.post(f"{API}/auth/telegram", json={"init_data": launch(7003, bot)}))
    h = {"Authorization": f"Bearer {tg['access_token']}"}
    assert (await client.post(f"{API}/auth/link", headers=h, json={})).status_code == 422
    assert (await client.post(f"{API}/auth/link", headers=await guest(client), json={})).status_code == 401
    c = await otp(client, "012100004", "LINK")
    root = good(await client.post(f"{API}/auth/link", headers=h, json={"challenge_id": c["challenge_id"], "code": c["dev_code"]}))["subject_id"]
    assert (await phone_buyer(client, "012100004"))[1]["subject_id"] == root
    other = good(await client.post(f"{API}/auth/telegram", json={"init_data": launch(7004, bot)}))
    c = await otp(client, "012100004", "LINK")
    r = await client.post(f"{API}/auth/link", headers={"Authorization": f"Bearer {other['access_token']}"}, json={"challenge_id": c["challenge_id"], "code": c["dev_code"]})
    assert code(r) == "ALREADY_LINKED"


async def test_at005_revocation_is_immediate(client):
    h, d = await phone_buyer(client, "012100005")
    h2, d2 = await phone_buyer(client, "012100005")
    good(await client.post(f"{API}/sessions/{d['session_id']}/revoke", headers=h))
    assert (await client.get(f"{API}/my/orders", headers=h)).status_code == 401
    good(await client.get(f"{API}/my/orders", headers=h2))  # only the named family ends
    stranger, _ = await phone_buyer(client, "012100006")
    assert (await client.post(f"{API}/sessions/{d2['session_id']}/revoke", headers=stranger)).status_code == 404


async def test_at005_refresh_rotation_detects_reuse(client):
    _, d = await phone_buyer(client, "012100007")
    n = good(await client.post(f"{API}/auth/buyer/refresh", json={"refresh_token": d["refresh_token"]}))
    assert (await client.post(f"{API}/auth/buyer/refresh", json={"refresh_token": d["refresh_token"]})).status_code == 401
    assert (await client.get(f"{API}/my/orders", headers={"Authorization": f"Bearer {n['access_token']}"})).status_code == 401


async def test_at005_staff_logout_ends_the_access_token(client):
    d = good(await client.post(f"{API}/auth/login", json={"username": "finance", "password": "Finance@2026!"}))
    h = {"Authorization": f"Bearer {d['access_token']}"}
    good(await client.get(f"{API}/auth/me", headers=h))
    r = await client.post(f"{API}/auth/logout", headers=h, json={"refresh_token": d.get("refresh_token")})
    assert r.status_code < 300, r.text
    assert (await client.get(f"{API}/auth/me", headers=h)).status_code == 401


async def test_identity_table_has_no_plain_phone(client):
    await phone_buyer(client, "012987654")
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(select(Identity))).scalars().all()
    assert rows and not any("987654" in (i.phone_cipher or "") + i.subject_hash for i in rows)


# ------------------------------------------------------------------------------------------------ M02
async def test_at006_at007_application_is_resumable_and_reviewed(client):
    h, _ = await new_owner(client, "012200001")
    m = good(await client.post(f"{API}/merchants", headers=h, json={"legal_name": "Half Done"}))
    assert good(await client.get(f"{API}/merchants", headers=h))[0]["legal_name"] == "Half Done"
    assert (await client.post(f"{API}/merchants/{m['id']}/submit", headers=h)).status_code == 422
    full = {"legal_name": "Half Done", "display_name_km": "ក", "display_name_en": "A", "contact_phone": "012200001"}
    m = good(await client.patch(f"{API}/merchants/{m['id']}", headers=h, json={**full, "version": m["version"]}))
    m = good(await client.post(f"{API}/merchants/{m['id']}/submit", headers=h))
    admin, old, url = await staff(client, "admin"), m["version"], f"{API}/merchants/{m['id']}/decision"
    assert (await client.post(url, headers=h, json={"version": old, "decision": "APPROVE", "reason": "myself"})).status_code == 403
    assert code(await client.post(url, headers=admin, json={"version": old - 1, "decision": "APPROVE", "reason": "late"})) == "STALE_VERSION"
    m = good(await client.post(url, headers=admin, json={"version": old, "decision": "REJECT", "reason": "licence missing"}))
    assert code(await client.post(f"{API}/shops", headers=h, json={"merchant_id": m["id"], "slug": "half-done", "name_km": "ក", "name_en": "A"})) == "MERCHANT_NOT_APPROVED"
    m = good(await client.post(f"{API}/merchants/{m['id']}/submit", headers=h))
    good(await client.post(url, headers=admin, json={"version": m["version"], "decision": "APPROVE", "reason": "licence received"}))
    history = good(await client.get(f"{API}/merchants", headers=h))[0]["decisions"]
    assert [d["decision"] for d in history] == ["REJECT", "APPROVE"] and history[0]["reason"] == "licence missing"


async def test_at008_slug_race_has_one_owner(client):
    h1, _ = await new_owner(client, "012200002")
    h2, _ = await new_owner(client, "012200003")
    m1, m2 = (await new_shop(client, h1))["merchant"], (await new_shop(client, h2))["merchant"]
    slug = f"race-{uuid.uuid4().hex[:6]}"
    rs = await asyncio.gather(*(client.post(f"{API}/shops", headers=h, json={"merchant_id": m["id"], "slug": slug, "name_km": "ក", "name_en": "A"}) for h, m in ((h1, m1), (h2, m2))))
    assert sorted(r.status_code for r in rs) == [201, 409]


async def test_at009_modes_are_per_outlet(client):
    h, sr = await staff(client, "owner"), await outlet("SR01")
    d = good(await client.get(f"{API}/outlets/{sr.id}/setup", headers=h))["outlet"]
    good(await client.patch(f"{API}/outlets/{sr.id}", headers=h, json={"version": d["version"], "modes": ["TABLE"]}))
    modes = {o["code"]: o["modes"] for o in good(await client.get(f"{API}/shops/chan-cafe/storefront"))["outlets"]}
    assert modes["SR01"] == ["TABLE"] and "PICKUP" in modes["PP01"]


async def test_at010_duties_are_bound_to_outlet_and_period(client):
    h, pp, sr = await staff(client, "owner"), await outlet("PP01"), await outlet("SR01")
    assert (await client.get(f"{API}/products", headers=await staff(client, "cashier"), params={"outlet_id": str(sr.id)})).status_code == 404
    t, _ = await new_staff(client, h, pp.shop_id, "CASHIER", outlet_id=str(pp.id), end_at=(clock.now() + timedelta(hours=1)).isoformat())
    good(await client.get(f"{API}/orders", headers=t))
    clock.shift(3601)
    assert (await client.get(f"{API}/orders", headers=t)).status_code == 403


async def test_at005_at010_revoked_duty_fails_at_once(client):
    h, pp = await staff(client, "owner"), await outlet("PP01")
    t, g = await new_staff(client, h, pp.shop_id, "KITCHEN", outlet_id=str(pp.id))
    good(await client.get(f"{API}/stations", headers=t, params={"outlet_id": str(pp.id)}))
    good(await client.post(f"{API}/grants/{g['id']}/revoke", headers=h, json={"reason": "left the shop"}))
    assert (await client.get(f"{API}/stations", headers=t, params={"outlet_id": str(pp.id)})).status_code == 403


async def test_at011_pages_resume_without_duplicates(client):
    h, o, op = await staff(client, "owner"), await outlet(), uuid.uuid4().hex

    async def up(page, data):
        return await client.post(f"{API}/catalog/imports", headers=h, data={"outlet_id": str(o.id), "operation_key": op, "page": page}, files={"file": ("p.jpg", data, "image/jpeg")})

    first = good(await up(1, photo("red")))
    assert (await up(2, b"not a picture")).status_code == 422
    good(await up(1, photo("red")))
    last = good(await up(2, photo("blue", "PNG")))
    assert last["id"] == first["id"] and [p["page"] for p in last["pages"]] == [1, 2]
    page = await client.get(f"{API}/catalog/imports/{last['id']}/pages/1", headers=h)
    assert page.status_code == 200 and page.headers["content-type"] == "image/webp"
    assert (await client.get(f"{API}/catalog/imports/{last['id']}/pages/1", headers=await staff(client, "cashier"))).status_code == 403


async def test_at012_at013_at031_import_review(client):
    h, o, tag = await staff(client, "owner"), await outlet(), uuid.uuid4().hex[:6].upper()
    imp = good(await client.post(f"{API}/catalog/imports", headers=h, data={"outlet_id": str(o.id), "operation_key": uuid.uuid4().hex}))
    url = f"{API}/catalog/imports/{imp['id']}"
    text = f"IA{tag} | តែបៃតង | Green tea | Drinks | 5,000\nIB{tag} | នំប៉័ង | Bread | Food | ?? 3x\nIB{tag} | ទឹក | Water | Snacks | 1000"
    imp = good(await client.post(f"{url}/parse", headers=h, json={"version": imp["version"], "text": text}))
    assert imp["rows"][0]["issues"] == [] and "PRICE" in imp["rows"][1]["issues"] and "DUPLICATE_ROW" in imp["rows"][2]["issues"]
    assert code(await client.post(f"{url}/approve", headers=h, json={"version": imp["version"]})) == "ROWS_BLOCKED"
    rows = [{k: v for k, v in r.items() if k != "issues"} for r in imp["rows"]]
    rows[1]["price"], rows[2]["sku"], rows[2]["unit"] = "3000", f"IC{tag}", "BARREL"
    imp = good(await client.put(f"{url}/rows", headers=h, json={"version": imp["version"], "rows": rows}))
    assert imp["rows"][2]["issues"] == ["UNIT"]
    rows[2]["unit"] = "BOTTLE"
    imp = good(await client.put(f"{url}/rows", headers=h, json={"version": imp["version"], "rows": rows}))
    a = good(await client.post(f"{url}/approve", headers=h, json={"version": imp["version"]}))
    b = good(await client.post(f"{url}/approve", headers=h, json={"version": imp["version"]}))
    assert a["created"] == b["created"] == [f"IA{tag}", f"IB{tag}", f"IC{tag}"] and b["replay"]
    assert len(good(await client.get(f"{API}/products", headers=h, params={"outlet_id": str(o.id), "q": tag}))) == 3


async def test_at014_at016_at032_activation_gate_and_receiver(client):
    h, _ = await new_owner(client, "012200004")
    s = (await new_shop(client, h))["shop"]
    assert code(await client.post(f"{API}/shops/{s['id']}/publish", headers=h)) == "NOT_READY"
    o = good(await client.post(f"{API}/outlets", headers=h, json={"shop_id": s["id"], "code": "KP01", "province": "Kampot", "khan": "Kampot", "sangkat": "Kampong Kandal", "hours": ALL_DAY}))
    good(await client.post(f"{API}/products", headers=h, json={"shop_id": s["id"], "title_km": "ម្រេច", "title_en": "Pepper", "category": "Spices", "skus": [{"code": "PEP"}]}))
    sku = good(await client.get(f"{API}/products", headers=h, params={"outlet_id": o["id"]}))[0]["skus"][0]
    good(await client.post(f"{API}/prices", headers=h, json={"outlet_id": o["id"], "sku_id": sku["id"], "amount": "12000"}))
    assert (await client.get(f"{API}/shops/{s['slug']}/storefront")).status_code == 404  # still a draft
    assert good(await client.get(f"{API}/shops/{s['id']}/preview", headers=h, params={"outlet": "KP01"}))["currency"] == "KHR"
    good(await client.post(f"{API}/shops/{s['id']}/publish", headers=h))
    assert good(await client.get(f"{API}/shops/{s['slug']}/storefront"))["outlets"][0]["tenders"] == ["COUNTER"]
    r = good(await client.post(f"{API}/outlets/{o['id']}/receivers", headers=h, json={"account_ref": "new@sandbox", "payee_name": "PEPPER CO", "currencies": ["KHR"]}))
    body = {"version": r["version"], "approve": True, "reason": "checked the account"}
    assert (await client.post(f"{API}/receivers/{r['id']}/decision", headers=h, json=body)).status_code == 403
    second, _ = await new_staff(client, h, s["id"], "FINANCE")
    good(await client.post(f"{API}/receivers/{r['id']}/decision", headers=second, json=body))
    assert good(await client.get(f"{API}/shops/{s['slug']}/storefront"))["outlets"][0]["tenders"] == ["KHQR", "COUNTER"]


async def test_at015_pause_keeps_accepted_work(client):
    h, o, item = await staff(client, "owner"), await outlet(), await new_item(client)
    _, order = await place(client, [(item["sku_id"], 1)])
    good(await act(client, h, order["order_id"], "ACCEPT"))
    who = await guest(client)
    q = await quote(client, who, await cart(client, who, [(item["sku_id"], 1)]))
    good(await client.post(f"{API}/outlets/{o.id}/pause", headers=h, json={"reason": "power cut"}))
    try:
        assert code(await checkout(client, who, q)) == "OUTLET_PAUSED"
        assert good(await client.get(f"{API}/orders/{order['order_id']}", headers=h))["tickets"][0]["state"] == "QUEUED"
        assert (await client.post(f"{API}/outlets/{o.id}/reopen", headers=await staff(client, "cashier"))).status_code == 403
    finally:
        good(await client.post(f"{API}/outlets/{o.id}/reopen", headers=h))
    good(await checkout(client, who, q), 201)


async def test_at134_cross_shop_request_is_hidden_and_audited(client):
    h, name = await new_owner(client, "012200005")
    pp = await outlet()
    await new_shop(client, h)
    r = await client.get(f"{API}/shops/{pp.shop_id}/staff", headers=h)
    assert r.status_code == 404 and "Chan" not in r.text
    uid = (await one(select(User).where(User.username == name))).id
    row = await one(select(AuditLog).where(AuditLog.user_id == uid, AuditLog.action == "DENIED"))
    assert row is not None and row.shop_id == pp.shop_id and row.new_values == {"status": 404}


async def test_admin_cannot_open_merchant_orders(client):
    admin = await staff(client, "admin")
    for path in ("orders", "payments", f"products?outlet_id={(await outlet()).id}"):
        assert (await client.get(f"{API}/{path}", headers=admin)).status_code == 403


# ------------------------------------------------------------------------------------------------ M03
async def test_at017_both_languages_one_sku(client):
    items = good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": "PP01", "q": "ឡាតេ"}))["items"]
    same = good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": "PP01", "q": "latte"}))["items"]
    assert items[0]["title_km"] and items[0]["title_en"] and items[0]["skus"][0]["id"] == same[0]["skus"][0]["id"]


async def test_at018_duplicate_codes_and_barcodes(client):
    h, bar = await staff(client, "owner"), f"99{uuid.uuid4().int % 10**10}"
    a = await new_item(client, barcode=bar)
    url = f"{API}/products/{a['product_id']}/skus"
    assert code(await client.post(url, headers=h, json={"code": "X" + uuid.uuid4().hex[:6], "barcode": bar})) == "DUPLICATE_SKU"
    assert code(await client.post(url, headers=h, json={"code": a["code"]})) == "DUPLICATE_SKU"


async def test_at019_at082_variants_sell_out_separately(client):
    h, o, tag = await staff(client, "owner"), await outlet(), uuid.uuid4().hex[:6].upper()
    good(await client.post(f"{API}/products", headers=h, json={"shop_id": str(o.shop_id), "title_km": "អាវ", "title_en": f"Shirt {tag}", "category": "Merchandise",
                                                            "skus": [{"code": f"{tag}-M", "attributes": {"size": "M"}}, {"code": f"{tag}-L", "attributes": {"size": "L"}}]}))
    skus = {s["code"][-1]: s["id"] for s in good(await client.get(f"{API}/products", headers=h, params={"outlet_id": str(o.id), "q": tag}))[0]["skus"]}
    for sid in skus.values():
        good(await client.post(f"{API}/prices", headers=h, json={"outlet_id": str(o.id), "sku_id": sid, "amount": "20000"}))
    good(await receipt(client, h, skus["L"], 3))
    seen = good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": "PP01", "q": tag}))["items"][0]["skus"]
    assert [s["attributes"]["size"] for s in seen] == ["L"]


async def test_at020_at038_option_rules(client):
    c1 = good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": "PP01", "q": "latte"}))["items"][0]["skus"][0]["id"]
    who = await guest(client)
    c = await cart(client, who, [])
    for bad in ([], ["size:M", "size:L"], ["size:XXL"], ["size:M", "syrup:gold"]):
        assert code(await client.put(f"{API}/carts/{c['id']}/lines/new", headers=who, json={"sku_id": c1, "qty": 1, "options": bad})) == "INVALID_OPTION"
    assert (await cart(client, who, [(c1, 1, ["size:L", "sugar:less"])]))["total"] == "9500"


async def test_at021_pack_demands_base_units_and_rejects_cycles(client):
    h, base = await staff(client, "owner"), await new_item(client, stock=20)
    pack = await new_item(client, stock=None, price="20000", tracking="RECIPE", unit="PACK")
    url = f"{API}/skus/{pack['sku_id']}/components"
    good(await client.put(url, headers=h, json=[{"component_sku_id": base["sku_id"], "factor": "6"}]))
    assert code(await client.put(url, headers=h, json=[{"component_sku_id": pack["sku_id"], "factor": "1"}])) == "CIRCULAR_RECIPE"
    _, order = await place(client, [(pack["sku_id"], 2)])
    assert (await balance(base["sku_id"])).held == 12
    good(await client.put(url, headers=h, json=[{"component_sku_id": base["sku_id"], "factor": "10"}]))
    good(await act(client, h, order["order_id"], "REJECT", reason="test over"))
    assert (await balance(base["sku_id"])).held == 0  # the old order gives back exactly what it took


async def test_at022_prices_never_overlap(client):
    h, o, item = await staff(client, "owner"), await outlet(), await new_item(client)
    body = {"outlet_id": str(o.id), "sku_id": item["sku_id"], "amount": "5000"}
    assert code(await client.post(f"{API}/prices", headers=h, json=body)) == "PRICE_OVERLAP"
    assert good(await client.post(f"{API}/prices", headers=h, json={**body, "replace_current": True}))["version"] == 2
    assert (await client.post(f"{API}/prices", headers=h, json={**body, "amount": "5000.50", "replace_current": True})).status_code == 422
    assert (await client.post(f"{API}/prices", headers=await staff(client, "cashier"), json=body)).status_code == 403


async def test_at024_pharmacy_items_stay_hidden(client):
    h, _ = await new_owner(client, "012200006")
    shop = (await new_shop(client, h, vertical="PHARMACY"))["shop"]
    o = good(await client.post(f"{API}/outlets", headers=h, json={"shop_id": shop["id"], "code": "PH01", "province": "Phnom Penh", "khan": "X", "sangkat": "Y", "hours": ALL_DAY}))
    p = good(await client.post(f"{API}/products", headers=h, json={"shop_id": shop["id"], "title_km": "ថ្នាំ", "title_en": "Tablets", "category": "Health", "skus": [{"code": "TAB"}]}))
    sku = good(await client.get(f"{API}/products", headers=h, params={"outlet_id": o["id"]}))[0]["skus"][0]["id"]
    good(await client.post(f"{API}/prices", headers=h, json={"outlet_id": o["id"], "sku_id": sku, "amount": "1000"}))
    good(await client.post(f"{API}/inventory/movements", headers={**h, **key()}, json={"outlet_id": o["id"], "sku_id": sku, "reason": "RECEIPT", "quantity": "5", "evidence": "delivery"}))
    good(await client.post(f"{API}/shops/{shop['id']}/publish", headers=h))
    who = await guest(client)
    c = good(await client.post(f"{API}/carts", headers=who, json={"outlet_id": o["id"]}))
    line, url = {"sku_id": sku, "qty": 1}, f"{API}/products/{p['id']}/pharmacy-review"
    assert (await client.put(f"{API}/carts/{c['id']}/lines/new", headers=who, json=line)).status_code == 404
    assert good(await client.get(f"{API}/shops/{shop['slug']}/catalog", params={"outlet": "PH01"}))["items"] == []
    assert (await client.post(url, headers=h, json={"approve": True, "reason": "my own"})).status_code == 403
    good(await client.post(url, headers=await staff(client, "admin"), json={"approve": True, "reason": "general sale"}))
    good(await client.put(f"{API}/carts/{c['id']}/lines/new", headers=who, json=line))


async def test_at030_schedule_hides_item(client):
    h, item = await staff(client, "owner"), await new_item(client)
    _, order = await place(client, [(item["sku_id"], 1)])
    hour = clock.local(clock.now()).hour
    span = ("02:00", "03:00") if hour >= 12 else ("20:00", "21:00")
    v = (await one(select(Product).where(Product.id == uuid.UUID(item["product_id"])))).version
    good(await client.patch(f"{API}/products/{item['product_id']}", headers=h, json={"version": v, "available_from": span[0], "available_to": span[1]}))
    assert good(await client.get(f"{API}/shops/chan-cafe/catalog", params={"outlet": "PP01", "q": item["code"]}))["items"] == []
    assert good(await client.get(f"{API}/orders/{order['order_id']}", headers=h))["lines"][0]["sku"] == item["code"]


async def test_product_photo_is_public_but_clean(client):
    h, item = await staff(client, "owner"), await new_item(client)
    b, exif = io.BytesIO(), Image.Exif()
    exif[0x010E] = "secret location"
    Image.new("RGB", (60, 60), "green").save(b, "JPEG", exif=exif)
    assert b"secret location" in b.getvalue()
    d = good(await client.post(f"{API}/products/{item['product_id']}/image", headers=h, files={"file": ("a.jpg", b.getvalue(), "image/jpeg")}))
    r = await client.get(f"{API}/media/products/{d['image_ref']}")
    assert r.status_code == 200 and b"secret location" not in r.content
    assert (await client.get(f"{API}/media/products/..%2f..%2fsecret")).status_code == 404


# ------------------------------------------------------------------------------------------------ M04
async def test_at025_at026_codes_resolve_to_their_own_branch(client):
    who = await guest(client)
    a = good(await client.get(f"{API}/entry/{await qr_token('T07', 'PP01')}", headers=who))
    b = good(await client.get(f"{API}/entry/{await qr_token('T07', 'SR01')}", headers=who))
    assert (a["outlet"]["code"], a["table"]["label"]) == ("PP01", "T07") and b["outlet"]["code"] == "SR01" and a["table"]["id"] != b["table"]["id"]
    assert good(await client.get(f"{API}/entry/{await qr_token(None, 'SR01')}", headers=who))["table"] is None


async def test_at027_table_swap_is_refused(client):
    item, who = await new_item(client), await guest(client)
    v = good(await client.get(f"{API}/entry/{await qr_token('T07')}", headers=who))
    q = await quote(client, who, await cart(client, who, [(item["sku_id"], 1)], visit=v["visit_id"]), "TABLE")
    assert q["table"] == "T07"
    assert code(await checkout(client, who, {**q, "table_id": str((await table("T08")).id)})) == "TABLE_MISMATCH"
    good(await checkout(client, who, q), 201)


async def test_at028_rotation_keeps_orders(client):
    h, o, item = await staff(client, "owner"), await outlet(), await new_item(client)
    old = await qr_token("T01")
    who, order = await place(client, [(item["sku_id"], 1)], table_label="T01")
    link = next(q for q in good(await client.get(f"{API}/outlets/{o.id}/qr-links", headers=h)) if q["table"] == "T01")
    new = good(await client.post(f"{API}/qr-links/{link['id']}/rotate", headers=h, json={"reason": "sticker damaged"}))
    r = await client.get(f"{API}/entry/{old}", headers=who)
    assert r.status_code == 410 and code(r) == "RESCAN_REQUIRED"
    assert good(await client.get(f"{API}/entry/{new['url'].rsplit('/', 1)[1]}", headers=who))["table"]["label"] == "T01"
    assert good(await client.get(f"{API}/orders/{order['order_id']}", headers=who))["table"] == "T01"


async def test_at029_entry_code_moves_no_money(client):
    async def intents():
        async with AsyncSessionLocal() as db:
            return (await db.execute(select(func.count(Intent.id)))).scalar()

    before = await intents()
    d = good(await client.get(f"{API}/entry/{await qr_token(None)}", headers=await guest(client)))
    assert await intents() == before and "qr" not in d and "amount" not in d
    assert (await client.get(f"{API}/qr.svg", params={"data": "x"})).headers["content-type"].startswith("image/svg")
