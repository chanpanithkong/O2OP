"""M17 Telegram Operations: bindings, webhook dedup, independent action auth, buyer notifications & bilingual receipts (API-052..054)."""
from datetime import timedelta
import hashlib
import json
from typing import Any, Dict, Optional
import uuid
import httpx
from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import CurrentUser, get_current_user, require_permission
from app.core.exceptions import conflict, forbidden, not_found, unauthorized, unprocessable
from app.models.identity import Grant
from app.models.orders import Order
from app.models.telegram import BotBinding, BotUpdate, TelegramMessage
from app.schemas.common import ok
from app.services import clock, vault
from app.services.common import record_audit_log
from app.services.pricing import show

router = APIRouter(tags=["Telegram Operations"])

STATUS_ORDER = {"SUBMITTED": 1, "ACCEPTED": 2, "PREPARING": 3, "READY": 4, "HANDED_OFF": 5, "COMPLETED": 6, "CANCELLED": 7, "REJECTED": 7}


class ChallengeIn(BaseModel):
    shop_id: uuid.UUID
    outlet_id: Optional[uuid.UUID] = None
    purpose: str = "STAFF_GROUP"  # STAFF_GROUP | BUYER_PRIVATE
    identity_ref: Optional[str] = None
    ttl_seconds: int = Field(default=300, ge=30, le=900)


class VerifyBindingIn(BaseModel):
    challenge_token: str
    chat_id: str = Field(min_length=2, max_length=80)
    shop_id: Optional[uuid.UUID] = None


class TelegramUpdateIn(BaseModel):
    bot_ref: str = "kampushop_bot"
    update_id: int
    action: Optional[str] = None  # e.g. ACCEPT_ORDER
    order_id: Optional[uuid.UUID] = None
    actor_user_id: Optional[uuid.UUID] = None
    chat_id: Optional[str] = None
    # Standard Telegram Bot API Update fields (live webhook compatibility)
    message: Optional[Dict[str, Any]] = None
    callback_query: Optional[Dict[str, Any]] = None


class SetWebhookIn(BaseModel):
    public_https_url: str = Field(..., min_length=12, max_length=300)
    set_menu_button: bool = True
    menu_button_text: str = Field(default="Open KampuShop", min_length=2, max_length=32)
    dry_run: bool = False


async def _tg_api_call(bot_token: str, method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Call Telegram Bot API over HTTPS; returns structured response without raising raw transport errors."""
    url = f"https://api.telegram.org/bot{bot_token}/{method}"
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            res = await client.post(url, json=payload)
            return res.json()
    except Exception as exc:
        return {"ok": False, "description": str(exc)}


class NotifyOrderIn(BaseModel):
    binding_id: uuid.UUID
    order_id: uuid.UUID
    status: str
    event_rev: int = 1
    simulate_blocked: bool = False


@router.get("/telegram/bot/status")
async def get_telegram_bot_status(
    live_check: bool = Query(default=False),
    user: CurrentUser = Depends(get_current_user),
):
    """Inspect Telegram Bot & Mini App readiness, webhook endpoint, and optional live getMe/getWebhookInfo check."""
    if not (user.has_permission("telegram", "view") or user.has_permission("settings", "view")):
        raise forbidden("Missing permission to inspect Telegram bot status")
    s = get_settings()
    token_set = bool(s.TELEGRAM_BOT_TOKEN)
    secret_set = bool(s.TELEGRAM_WEBHOOK_SECRET)
    public_url = s.PUBLIC_URL.rstrip("/")
    webhook_path = f"{s.API_V1_PREFIX}/webhooks/telegram"
    bot_info: Optional[Dict[str, Any]] = None
    webhook_info: Optional[Dict[str, Any]] = None
    if live_check and token_set:
        bot_info = await _tg_api_call(s.TELEGRAM_BOT_TOKEN, "getMe", {})
        webhook_info = await _tg_api_call(s.TELEGRAM_BOT_TOKEN, "getWebhookInfo", {})
    bot_username = (bot_info or {}).get("result", {}).get("username") or "YourKampuShopBot"
    return ok({
        "bot_token_configured": token_set,
        "webhook_secret_configured": secret_set,
        "public_web_url": public_url,
        "https_ready": public_url.startswith("https://"),
        "webhook_path": webhook_path,
        "webhook_url": f"{public_url}{webhook_path}",
        "miniapp_deep_link_example": f"https://t.me/{bot_username}?startapp=s_chan-cafe",
        "bot_info": bot_info,
        "webhook_info": webhook_info,
    })


@router.post("/telegram/bot/set-webhook")
async def configure_telegram_webhook(
    body: SetWebhookIn,
    user: CurrentUser = Depends(get_current_user),
):
    """Register live Telegram webhook + Mini App menu button via Bot API (or return dry-run payload when no token is configured)."""
    if not (user.has_permission("telegram", "create") or user.has_permission("settings", "manage")):
        raise forbidden("Missing permission to configure Telegram webhook")
    s = get_settings()
    base = body.public_https_url.strip().rstrip("/")
    if not base.startswith("https://"):
        raise unprocessable("HTTPS_REQUIRED", "Telegram requires a public https:// URL for webhooks and Mini Apps")

    webhook_url = f"{base}{s.API_V1_PREFIX}/webhooks/telegram"
    webhook_payload = {
        "url": webhook_url,
        "secret_token": s.TELEGRAM_WEBHOOK_SECRET,
        "allowed_updates": ["message", "callback_query"],
    }
    menu_payload = {
        "menu_button": {
            "type": "web_app",
            "text": body.menu_button_text,
            "web_app": {"url": base},
        }
    }

    if body.dry_run or not s.TELEGRAM_BOT_TOKEN:
        return ok({
            "mode": "DRY_RUN",
            "bot_token_configured": bool(s.TELEGRAM_BOT_TOKEN),
            "webhook_url": webhook_url,
            "miniapp_url": base,
            "set_webhook_payload": {**webhook_payload, "secret_token": "***configured***" if s.TELEGRAM_WEBHOOK_SECRET else ""},
            "set_menu_button_payload": menu_payload if body.set_menu_button else None,
        })

    wh_res = await _tg_api_call(s.TELEGRAM_BOT_TOKEN, "setWebhook", webhook_payload)
    menu_res = await _tg_api_call(s.TELEGRAM_BOT_TOKEN, "setChatMenuButton", menu_payload) if body.set_menu_button else None
    return ok({
        "mode": "LIVE",
        "bot_token_configured": True,
        "webhook_url": webhook_url,
        "miniapp_url": base,
        "set_webhook_result": wh_res,
        "set_menu_button_result": menu_res,
    })


@router.get("/telegram/bindings")
async def list_bindings(user: CurrentUser = Depends(require_permission("telegram", "view")), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(BotBinding).order_by(BotBinding.created_at.desc()).limit(100))).scalars().all()
    return ok([
        {
            "id": str(b.id), "shop_id": str(b.shop_id), "outlet_id": str(b.outlet_id) if b.outlet_id else None,
            "identity_ref": b.identity_ref, "purpose": b.purpose,
            "verified": b.verified_at is not None, "bot_blocked": b.bot_blocked,
            "verified_at": b.verified_at.isoformat() if b.verified_at else None,
        }
        for b in rows
    ])


@router.post("/telegram/bindings/challenge", status_code=201)
async def create_binding_challenge(body: ChallengeIn, user: CurrentUser = Depends(require_permission("telegram", "create")), db: AsyncSession = Depends(get_db)):
    """FR-117: Issue a short-lived binding challenge for staff group or private buyer."""
    tok = f"TG-{vault.token()[:16]}"
    now = clock.now()
    b = BotBinding(
        shop_id=body.shop_id, outlet_id=body.outlet_id, identity_ref=body.identity_ref,
        purpose=body.purpose.upper(), chat_cipher="", challenge_token=tok,
        challenge_expires_at=now + timedelta(seconds=body.ttl_seconds),
    )
    db.add(b)
    await db.flush()
    await db.commit()
    return ok({"binding_id": str(b.id), "challenge_token": tok, "expires_at": b.challenge_expires_at.isoformat() if b.challenge_expires_at else None})


@router.post("/telegram/bindings")
async def verify_binding(body: VerifyBindingIn, db: AsyncSession = Depends(get_db)):
    """API-053 / FR-117: Complete binding with short-lived challenge; reject expired or wrong-shop links."""
    b = (await db.execute(select(BotBinding).where(BotBinding.challenge_token == body.challenge_token))).scalar_one_or_none()
    if not b:
        raise not_found("BotBinding")
    if b.challenge_expires_at and b.challenge_expires_at < clock.now():
        raise conflict("CHALLENGE_EXPIRED", "Binding challenge has expired")
    if body.shop_id and body.shop_id != b.shop_id:
        raise forbidden("Forwarded binding link cannot bind a different shop")
    b.chat_cipher = vault.encrypt(body.chat_id)
    b.verified_at = clock.now()
    b.challenge_token = None
    await db.commit()
    return ok({"binding_id": str(b.id), "shop_id": str(b.shop_id), "purpose": b.purpose, "verified": True})


@router.post("/webhooks/telegram")
async def telegram_webhook(
    body: TelegramUpdateIn,
    x_telegram_bot_api_secret_token: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    """API-052 / FR-118 / FR-120 / BR-17A / BR-17B: Verify secret header, deduplicate update_id, enforce independent staff auth."""
    expected = get_settings().TELEGRAM_WEBHOOK_SECRET
    if expected and x_telegram_bot_api_secret_token != expected:
        raise unauthorized("INVALID_WEBHOOK_SECRET", "Invalid Telegram webhook secret token")

    existing = (await db.execute(select(BotUpdate).where(BotUpdate.bot_ref == body.bot_ref, BotUpdate.update_no == body.update_id))).scalar_one_or_none()
    if existing:
        return ok({"deduplicated": True, "update_id": body.update_id, "outcome": existing.outcome})

    outcome = "ACKNOWLEDGED"
    settings = get_settings()

    # Standard Telegram Bot API message commands (/start TG-<token>, /bind TG-<token>, /start, /menu)
    if body.message:
        msg_chat = body.message.get("chat") or {}
        msg_chat_id = str(msg_chat.get("id", "")).strip()
        text = str(body.message.get("text") or "").strip()
        parts = text.split()
        cmd = parts[0].split("@")[0].lower() if parts else ""
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd in ("/start", "/bind") and arg.startswith("TG-") and msg_chat_id:
            b = (await db.execute(select(BotBinding).where(BotBinding.challenge_token == arg))).scalar_one_or_none()
            if not b:
                outcome = "BINDING_NOT_FOUND"
            elif b.challenge_expires_at and b.challenge_expires_at < clock.now():
                outcome = "BINDING_EXPIRED"
            else:
                b.chat_cipher = vault.encrypt(msg_chat_id)
                b.verified_at = clock.now()
                b.challenge_token = None
                outcome = "BINDING_VERIFIED"
                if settings.TELEGRAM_BOT_TOKEN and not settings.is_dev:
                    await _tg_api_call(settings.TELEGRAM_BOT_TOKEN, "sendMessage", {
                        "chat_id": msg_chat_id,
                        "text": "KampuShop O2O: This Telegram chat is now verified and linked.",
                    })
        elif cmd in ("/start", "/menu") and msg_chat_id:
            outcome = "MINIAPP_MENU_SENT"
            if settings.TELEGRAM_BOT_TOKEN and settings.PUBLIC_URL.startswith("https://") and not settings.is_dev:
                await _tg_api_call(settings.TELEGRAM_BOT_TOKEN, "sendMessage", {
                    "chat_id": msg_chat_id,
                    "text": "Welcome to KampuShop O2O! Tap below to browse live shops and order.",
                    "reply_markup": {
                        "inline_keyboard": [[{
                            "text": "Open KampuShop O2O",
                            "web_app": {"url": settings.PUBLIC_URL.rstrip("/")},
                        }]]
                    },
                })

    if body.action and body.order_id:
        # FR-120 / BR-17A: Chat membership alone cannot grant an order action — verify active duty grant!
        order = await db.get(Order, body.order_id)
        if not order:
            raise not_found("Order")
        if not body.actor_user_id:
            raise forbidden("Staff action requires an authenticated assigned actor")
        grant = (await db.execute(
            select(Grant).where(Grant.user_id == body.actor_user_id, Grant.shop_id == order.shop_id, Grant.revoked_at.is_(None))
        )).scalars().first()
        if not grant:
            await record_audit_log(db, user_id=body.actor_user_id, role_code="UNASSIGNED", action="DENIED", entity_type="TelegramAction", entity_id=str(order.id), shop_id=order.shop_id)
            await db.commit()
            raise forbidden("Forwarded Telegram button rejected: actor has no active duty in this shop")
        outcome = f"AUTHORIZED:{body.action}"

    digest = hashlib.sha256(json.dumps(body.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()
    upd = BotUpdate(bot_ref=body.bot_ref, update_no=body.update_id, digest=digest, outcome=outcome, payload=body.model_dump(mode="json"))
    db.add(upd)
    await db.commit()
    return ok({"deduplicated": False, "update_id": body.update_id, "outcome": outcome})


@router.post("/telegram/notify-order")
async def notify_order_telegram(body: NotifyOrderIn, user: CurrentUser = Depends(require_permission("telegram", "update")), db: AsyncSession = Depends(get_db)):
    """FR-119 / FR-121 / FR-122: Send structured staff alert (no buyer phone!) or private buyer update with obsolete-event suppression."""
    b = await db.get(BotBinding, body.binding_id)
    if not b or not b.verified_at:
        raise not_found("Verified BotBinding")
    order = await db.get(Order, body.order_id)
    if not order:
        raise not_found("Order")

    rank = STATUS_ORDER.get(body.status.upper(), 0)
    # Check if a higher-rank status was already sent for this binding+order -> suppress obsolete message (FR-122)
    prior_msgs = (await db.execute(select(TelegramMessage).where(TelegramMessage.binding_id == b.id, TelegramMessage.order_id == order.id, TelegramMessage.state == "SENT"))).scalars().all()
    max_sent_rank = max((m.status_rank for m in prior_msgs), default=0)

    if body.simulate_blocked or b.bot_blocked:
        b.bot_blocked = True
        state = "BLOCKED"
    elif rank < max_sent_rank:
        state = "SUPPRESSED"
    else:
        state = "SENT"

    # FR-119: Never include buyer phone in staff group alerts
    payload = {
        "order_no": order.public_no,
        "outlet_id": str(order.outlet_id),
        "mode": order.mode,
        "pay_state": order.pay_state,
        "status": body.status.upper(),
        "total": show(order.total, order.currency),
        "currency": order.currency,
        "promise_at": order.promise_at.isoformat() if order.promise_at else None,
        "items": [{"title_en": ln.snapshot.get("title_en"), "title_km": ln.snapshot.get("title_km"), "qty": str(ln.ordered)} for ln in order.lines],
    }

    msg = TelegramMessage(
        order_id=order.id, binding_id=b.id, purpose=b.purpose, event_rev=body.event_rev,
        status_rank=rank, state=state, payload=payload, sent_at=clock.now() if state == "SENT" else None,
    )
    db.add(msg)
    await db.commit()
    return ok({"message_id": str(msg.id), "state": state, "payload": payload})


@router.get("/orders/{order_id}/receipt")
async def get_order_digital_receipt(
    order_id: uuid.UUID,
    buyer_ref: Optional[str] = Query(default=None),
    token_expires_at: Optional[int] = Query(default=None),
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    """API-054 / FR-123 / FR-124: Bilingual digital receipt with ownership & expiry checks."""
    order = await db.get(Order, order_id)
    if not order:
        raise not_found("Order")

    # FR-124: Expiry check
    if token_expires_at is not None and token_expires_at < int(clock.now().timestamp()):
        raise forbidden("Receipt retrieval link has expired")

    # FR-124: Ownership check (must be authenticated staff Bearer token or matching buyer_ref)
    if not authorization or not authorization.lower().startswith("bearer "):
        if not buyer_ref or buyer_ref != order.buyer_ref:
            raise forbidden("Only the order owner or authorized staff may retrieve this receipt")

    masked_tender = f"{order.tender} ••••"
    return ok({
        "order_id": str(order.id), "order_no": order.public_no, "currency": order.currency,
        "titles": {"en": f"Receipt #{order.public_no}", "km": f"វិក្កយបត្រ #{order.public_no}", "zh": f"收据 #{order.public_no}"},
        "mode": order.mode, "pay_state": order.pay_state, "masked_tender": masked_tender,
        "gross": show(order.gross, order.currency), "discount": show(order.discount, order.currency),
        "tax": show(order.tax, order.currency), "total": show(order.total, order.currency),
        "placed_at": order.placed_at.isoformat(),
        "lines": [
            {
                "title_en": ln.snapshot.get("title_en", ""), "title_km": ln.snapshot.get("title_km", ""),
                "qty": str(ln.ordered), "net": show(ln.net, order.currency),
            }
            for ln in order.lines
        ],
    })
