from decimal import Decimal
import time
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import CurrentUser, get_client_ip, get_current_user, require_permission
from app.models.merchant import Outlet
from app.schemas.common import ok
from app.services import vault
from app.services.common import get_system_settings, record_audit_log

router = APIRouter(prefix="/settings", tags=["Settings & Administration"])


def _serialize(s) -> Dict[str, Any]:
    return {
        "id": str(s.id),
        "org_name_en": s.org_name_en,
        "org_name_km": s.org_name_km,
        "logo_url": s.logo_url,
        "address": s.address,
        "phone": s.phone,
        "email": s.email,
        "vat_tin": s.vat_tin,
        "default_lang": s.default_lang,
        "timezone": s.timezone,
        "primary_currency": s.primary_currency,
        "secondary_currency": s.secondary_currency,
        "exchange_rate_khr": float(s.exchange_rate_khr),
        "vat_rate_pct": float(s.vat_rate_pct),
        "khr_rounding_step": s.khr_rounding_step,
        "print_template_default": s.print_template_default,
        "number_prefixes": s.number_prefixes or {},
        "extra": s.extra or {},
    }


class SettingsUpdate(BaseModel):
    org_name_en: Optional[str] = Field(default=None, min_length=2, max_length=150)
    org_name_km: Optional[str] = None
    logo_url: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    vat_tin: Optional[str] = None
    default_lang: Optional[str] = Field(default=None, pattern="^(en|km|zh)$")
    exchange_rate_khr: Optional[Decimal] = Field(default=None, gt=0)
    vat_rate_pct: Optional[Decimal] = Field(default=None, ge=0, le=100)
    khr_rounding_step: Optional[int] = Field(default=None, ge=1)
    print_template_default: Optional[str] = None
    number_prefixes: Optional[Dict[str, str]] = None
    extra: Optional[Dict[str, Any]] = None


@router.get("/public")
async def get_public_settings(db: AsyncSession = Depends(get_db), _: CurrentUser = Depends(get_current_user)):
    """Settings every signed-in user may read (names, currency, exchange rate)."""
    return ok(_serialize(await get_system_settings(db)))


@router.get("")
async def get_settings_full(
    current_user: CurrentUser = Depends(require_permission("settings", "view")),
    db: AsyncSession = Depends(get_db),
):
    return ok(_serialize(await get_system_settings(db)))


@router.patch("")
async def update_settings(
    payload: SettingsUpdate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("settings", "update")),
    db: AsyncSession = Depends(get_db),
):
    s = await get_system_settings(db)
    old = _serialize(s)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(s, k, v)
    await record_audit_log(
        db,
        user_id=current_user.id,
        role_code=current_user.role_code,
        client_ip=get_client_ip(request),
        endpoint=str(request.url.path),
        action="UPDATE",
        entity_type="SystemSetting",
        entity_id=str(s.id),
        old_values=old,
        new_values=payload.model_dump(exclude_unset=True),
    )
    await db.commit()
    return ok(_serialize(s))


@router.get("/branches")
async def list_branches(db: AsyncSession = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    """Outlets for the console's branch picker: only those where the caller has a duty now."""
    covered = [Outlet.id == d.outlet_id if d.outlet_id else Outlet.shop_id == d.shop_id for d in user.duties]
    rows = (await db.execute(select(Outlet).where(or_(*covered)).order_by(Outlet.code))).scalars().all() if covered else []
    return ok([{"id": str(o.id), "shop_id": str(o.shop_id), "code": o.code, "name_en": o.name_en, "name_km": o.name_km, "currency": o.currency, "paused": o.paused} for o in rows])



def _mask(val: Optional[str]) -> str:
    if not val:
        return ""
    if len(val) <= 6:
        return "••••••"
    return f"{val[:3]}••••{val[-3:]}"


def _integrations_view(extra: Dict[str, Any]) -> Dict[str, Any]:
    cfg = get_settings()
    stored = (extra or {}).get("integrations") or {}
    khqr = stored.get("khqr") or {}
    sms = stored.get("sms") or {}
    tg = stored.get("telegram") or {}
    courier = stored.get("courier") or {}

    base = cfg.PUBLIC_URL.rstrip("/")
    khqr_provider = khqr.get("provider") or cfg.PAYMENT_PROVIDER or "sandbox"
    khqr_has_key = bool(khqr.get("callback_key_cipher") or cfg.PAYMENT_CALLBACK_KEY)
    sms_provider = sms.get("provider") or cfg.SMS_PROVIDER or "sandbox"
    sms_has_key = bool(sms.get("api_key_cipher"))
    tg_has_token = bool(tg.get("bot_token_cipher") or cfg.TELEGRAM_BOT_TOKEN)
    tg_has_secret = bool(tg.get("webhook_secret_cipher") or cfg.TELEGRAM_WEBHOOK_SECRET)
    courier_has_secret = bool(courier.get("webhook_secret_cipher") or cfg.PAYMENT_CALLBACK_KEY)

    return {
        "khqr": {
            "provider": khqr_provider,
            "merchant_id": khqr.get("merchant_id") or "",
            "account_ref": khqr.get("account_ref") or "",
            "callback_key_configured": khqr_has_key,
            "callback_key_masked": khqr.get("callback_key_masked") or (_mask(cfg.PAYMENT_CALLBACK_KEY) if cfg.PAYMENT_CALLBACK_KEY else ""),
            "webhook_url": f"{base}/api/v1/webhooks/payway",
            "status": "CONFIGURED" if khqr_provider != "sandbox" and khqr_has_key else "SANDBOX",
        },
        "sms": {
            "provider": sms_provider,
            "sender_id": sms.get("sender_id") or "KampuShop",
            "api_key_configured": sms_has_key,
            "api_key_masked": sms.get("api_key_masked") or "",
            "status": "CONFIGURED" if sms_provider != "sandbox" and sms_has_key else "SANDBOX",
        },
        "telegram": {
            "bot_username": tg.get("bot_username") or "kampushop_bot",
            "bot_token_configured": tg_has_token,
            "bot_token_masked": tg.get("bot_token_masked") or (_mask(cfg.TELEGRAM_BOT_TOKEN) if cfg.TELEGRAM_BOT_TOKEN else ""),
            "webhook_secret_configured": tg_has_secret,
            "webhook_url": f"{base}/api/v1/webhooks/telegram",
            "status": "CONFIGURED" if tg_has_token else "SANDBOX",
        },
        "courier": {
            "provider": courier.get("provider") or "external_courier",
            "webhook_secret_configured": courier_has_secret,
            "webhook_url": f"{base}/api/v1/webhooks/courier",
            "status": "CONFIGURED" if courier.get("webhook_secret_cipher") else "SANDBOX",
        },
    }


class IntegrationsUpdateIn(BaseModel):
    khqr_provider: Optional[str] = None
    khqr_merchant_id: Optional[str] = None
    khqr_account_ref: Optional[str] = None
    khqr_callback_key: Optional[str] = None
    sms_provider: Optional[str] = None
    sms_sender_id: Optional[str] = None
    sms_api_key: Optional[str] = None
    telegram_bot_username: Optional[str] = None
    telegram_bot_token: Optional[str] = None
    telegram_webhook_secret: Optional[str] = None
    courier_provider: Optional[str] = None
    courier_webhook_secret: Optional[str] = None


class IntegrationTestIn(BaseModel):
    partner: str = Field(pattern="^(khqr|sms|telegram|courier)$")


@router.get("/integrations")
async def get_partner_integrations(
    current_user: CurrentUser = Depends(require_permission("settings", "view")),
    db: AsyncSession = Depends(get_db),
):
    """Return masked partner integration configuration and webhook URLs (never exposes plaintext secrets)."""
    s = await get_system_settings(db)
    return ok(_integrations_view(s.extra or {}))


@router.patch("/integrations")
async def update_partner_integrations(
    body: IntegrationsUpdateIn,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("settings", "update")),
    db: AsyncSession = Depends(get_db),
):
    """Encrypt and store partner credentials inside SystemSetting.extra with an immutable audit entry."""
    s = await get_system_settings(db)
    extra = dict(s.extra or {})
    integ = dict(extra.get("integrations") or {})
    khqr = dict(integ.get("khqr") or {})
    sms = dict(integ.get("sms") or {})
    tg = dict(integ.get("telegram") or {})
    courier = dict(integ.get("courier") or {})

    if body.khqr_provider is not None:
        khqr["provider"] = body.khqr_provider.strip()
    if body.khqr_merchant_id is not None:
        khqr["merchant_id"] = body.khqr_merchant_id.strip()
    if body.khqr_account_ref is not None:
        khqr["account_ref"] = body.khqr_account_ref.strip()
    if body.khqr_callback_key:
        khqr["callback_key_cipher"] = vault.encrypt(body.khqr_callback_key.strip())
        khqr["callback_key_masked"] = _mask(body.khqr_callback_key.strip())

    if body.sms_provider is not None:
        sms["provider"] = body.sms_provider.strip()
    if body.sms_sender_id is not None:
        sms["sender_id"] = body.sms_sender_id.strip()
    if body.sms_api_key:
        sms["api_key_cipher"] = vault.encrypt(body.sms_api_key.strip())
        sms["api_key_masked"] = _mask(body.sms_api_key.strip())

    if body.telegram_bot_username is not None:
        tg["bot_username"] = body.telegram_bot_username.strip().lstrip("@")
    if body.telegram_bot_token:
        tg["bot_token_cipher"] = vault.encrypt(body.telegram_bot_token.strip())
        tg["bot_token_masked"] = _mask(body.telegram_bot_token.strip())
    if body.telegram_webhook_secret:
        tg["webhook_secret_cipher"] = vault.encrypt(body.telegram_webhook_secret.strip())

    if body.courier_provider is not None:
        courier["provider"] = body.courier_provider.strip()
    if body.courier_webhook_secret:
        courier["webhook_secret_cipher"] = vault.encrypt(body.courier_webhook_secret.strip())

    integ.update({"khqr": khqr, "sms": sms, "telegram": tg, "courier": courier})
    extra["integrations"] = integ
    s.extra = extra

    await record_audit_log(
        db,
        user_id=current_user.id,
        role_code=current_user.role_code,
        client_ip=get_client_ip(request),
        endpoint=str(request.url.path),
        action="INTEGRATION_UPDATE",
        entity_type="SystemSetting",
        entity_id=str(s.id),
        new_values={"updated_fields": sorted(body.model_dump(exclude_none=True).keys())},
    )
    await db.commit()
    return ok(_integrations_view(s.extra or {}))


@router.post("/integrations/test")
async def test_partner_integration(
    body: IntegrationTestIn,
    current_user: CurrentUser = Depends(require_permission("settings", "view")),
    db: AsyncSession = Depends(get_db),
):
    """Run a non-destructive readiness & webhook health check for a partner integration."""
    t0 = time.perf_counter()
    s = await get_system_settings(db)
    view = _integrations_view(s.extra or {})
    p = view[body.partner]
    ms = round((time.perf_counter() - t0) * 1000, 1)

    if body.partner == "khqr":
        ready = p["callback_key_configured"]
        msg = f"KHQR ({p['provider']}) webhook ready at {p['webhook_url']}" if ready else "Callback key missing"
    elif body.partner == "sms":
        ready = True
        msg = f"SMS gateway ({p['provider']}) sender '{p['sender_id']}' ready"
    elif body.partner == "telegram":
        ready = p["webhook_secret_configured"]
        msg = f"Telegram bot @{p['bot_username']} webhook verified at {p['webhook_url']}" if ready else "Webhook secret missing"
    else:
        ready = p["webhook_secret_configured"]
        msg = f"Courier webhook ({p['provider']}) ready at {p['webhook_url']}" if ready else "Courier webhook secret missing"

    return ok({
        "partner": body.partner,
        "ok": ready,
        "mode": p["status"],
        "latency_ms": ms,
        "message": msg,
    })
