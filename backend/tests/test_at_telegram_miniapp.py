"""Acceptance tests for Telegram Mini App & Live Bot Setup endpoints."""
import pytest
from httpx import AsyncClient

from app.core.config import get_settings


async def _login(client: AsyncClient, username: str, password: str) -> dict:
    res = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


@pytest.mark.asyncio
async def test_telegram_bot_status_and_set_webhook(client: AsyncClient):
    headers = await _login(client, "admin", "Admin@2026!")

    st = await client.get("/api/v1/telegram/bot/status", headers=headers)
    assert st.status_code == 200, st.text
    data = st.json()["data"]
    assert data["webhook_path"] == "/api/v1/webhooks/telegram"
    assert "miniapp_deep_link_example" in data

    # Reject non-HTTPS URLs (Telegram requires HTTPS for webhooks & Mini Apps)
    bad = await client.post(
        "/api/v1/telegram/bot/set-webhook",
        headers=headers,
        json={"public_https_url": "http://localhost:8082", "dry_run": True},
    )
    assert bad.status_code == 422

    # Valid HTTPS dry-run returns webhook & Mini App menu button payloads
    ok_res = await client.post(
        "/api/v1/telegram/bot/set-webhook",
        headers=headers,
        json={"public_https_url": "https://shop.kampushop.kh", "set_menu_button": True, "dry_run": True},
    )
    assert ok_res.status_code == 200, ok_res.text
    d = ok_res.json()["data"]
    assert d["mode"] == "DRY_RUN"
    assert d["webhook_url"] == "https://shop.kampushop.kh/api/v1/webhooks/telegram"
    assert d["set_menu_button_payload"]["menu_button"]["type"] == "web_app"
    assert d["set_menu_button_payload"]["menu_button"]["web_app"]["url"] == "https://shop.kampushop.kh"


@pytest.mark.asyncio
async def test_telegram_live_webhook_start_commands_and_autobind(client: AsyncClient):
    owner_h = await _login(client, "owner", "Owner@2026!")
    branches = (await client.get("/api/v1/settings/branches", headers=owner_h)).json()["data"]
    shop_id = branches[0]["shop_id"]

    # Create binding challenge
    ch = await client.post(
        "/api/v1/telegram/bindings/challenge",
        headers=owner_h,
        json={"shop_id": shop_id, "purpose": "STAFF_GROUP"},
    )
    assert ch.status_code == 201, ch.text
    tok = ch.json()["data"]["challenge_token"]

    secret_h = {"X-Telegram-Bot-Api-Secret-Token": get_settings().TELEGRAM_WEBHOOK_SECRET}

    # Standard Telegram Bot API Update: /start TG-<token> auto-verifies binding
    wh = await client.post(
        "/api/v1/webhooks/telegram",
        headers=secret_h,
        json={
            "update_id": 990001,
            "message": {"chat": {"id": -10099887766}, "text": f"/start {tok}"},
        },
    )
    assert wh.status_code == 200, wh.text
    assert wh.json()["data"]["outcome"] == "BINDING_VERIFIED"

    # Duplicate update_id is deduplicated cleanly
    dup = await client.post(
        "/api/v1/webhooks/telegram",
        headers=secret_h,
        json={
            "update_id": 990001,
            "message": {"chat": {"id": -10099887766}, "text": f"/start {tok}"},
        },
    )
    assert dup.status_code == 200
    assert dup.json()["data"]["deduplicated"] is True

    # Standard /menu command returns MINIAPP_MENU_SENT
    menu_wh = await client.post(
        "/api/v1/webhooks/telegram",
        headers=secret_h,
        json={
            "update_id": 990002,
            "message": {"chat": {"id": 12345678}, "text": "/menu"},
        },
    )
    assert menu_wh.status_code == 200, menu_wh.text
    assert menu_wh.json()["data"]["outcome"] == "MINIAPP_MENU_SENT"
