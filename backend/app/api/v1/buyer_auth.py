"""M01: phone codes, Telegram launch, channel linking, buyer sessions and owner sign-up."""
from datetime import timedelta
import hashlib
import hmac
import json
import re
from typing import Optional
from urllib.parse import parse_qsl
import uuid
import jwt
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import Buyer, CurrentUser, get_buyer, get_principal
from app.core.exceptions import AppException, conflict, not_found, rate_limited, unauthorized, unprocessable
from app.core.security import hash_password, validate_password_strength
from app.models.auth import RefreshToken, Role, User
from app.models.identity import BuyerSession, Challenge, Identity
from app.schemas.common import ok
from app.services import clock, vault
from app.services.tx import audit, lock, write_lock

router = APIRouter(tags=["Buyer identity"])
PHONE = re.compile(r"^(\+855|0)[1-9][0-9]{7,8}$")
PURPOSES = "^(LOGIN|LINK|OWNER_SIGNUP)$"


def normal_phone(raw: str) -> str:
    raw = re.sub(r"[\s-]", "", raw)
    if not PHONE.match(raw):
        raise unprocessable("INVALID_PHONE", "Enter a Cambodian phone number, e.g. 012 345 678", "សូមបញ្ចូលលេខទូរសព្ទកម្ពុជា")
    return "+855" + raw[1:] if raw.startswith("0") else raw


class OtpIn(BaseModel):
    phone: str = Field(..., max_length=20)
    purpose: str = Field(default="LOGIN", pattern=PURPOSES)


class VerifyIn(BaseModel):
    challenge_id: uuid.UUID
    code: str = Field(..., pattern=r"^\d{6}$")


class TelegramIn(BaseModel):
    init_data: str = Field(..., min_length=10, max_length=4096)


class LinkIn(BaseModel):
    challenge_id: Optional[uuid.UUID] = None
    code: Optional[str] = Field(default=None, pattern=r"^\d{6}$")
    init_data: Optional[str] = Field(default=None, max_length=4096)


class RefreshIn(BaseModel):
    refresh_token: str = Field(..., min_length=40, max_length=200)


class OwnerSignupIn(VerifyIn):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name_en: str = Field(..., min_length=2, max_length=120)
    full_name_km: Optional[str] = Field(default=None, max_length=120)


def _access(session: BuyerSession) -> str:
    s = get_settings()
    exp = clock.now() + timedelta(minutes=s.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(session.identity_id), "sid": str(session.id), "type": "buyer", "exp": int(exp.timestamp())}, s.JWT_SECRET_KEY, algorithm=s.JWT_ALGORITHM)


async def _open_session(db: AsyncSession, identity: Identity, request: Request, launch_hash: Optional[str] = None) -> dict:
    secret = vault.token()
    row = BuyerSession(
        id=uuid.uuid4(), identity_id=identity.id, device_hash=vault.digest(request.headers.get("User-Agent", "")), refresh_hash=vault.digest(secret),
        launch_hash=launch_hash, expires_at=clock.now() + timedelta(days=get_settings().REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(row)
    await db.flush()
    return {"access_token": _access(row), "refresh_token": f"{row.id}.{secret}", "session_id": str(row.id), "subject_id": str(identity.primary_id or identity.id)}


@router.get("/auth/options")
async def sign_in_options():
    """What the public pages may offer here. Demo accounts and the test bank exist only in development."""
    s = get_settings()
    return ok({"demo": s.is_dev, "phone_codes": s.is_dev or bool(s.SMS_PROVIDER), "telegram": bool(s.TELEGRAM_BOT_TOKEN)})


@router.post("/auth/guest")
async def guest_session():
    """Opaque guest scope (FR-037). The server keeps only its hash, on records the guest creates."""
    return ok({"guest_token": vault.token()})


@router.post("/auth/otp", status_code=202)
async def request_code(payload: OtpIn, db: AsyncSession = Depends(get_db)):
    """API-001. At most three codes per number per minute (FR-002)."""
    s = get_settings()
    phone = normal_phone(payload.phone)
    if not s.SMS_PROVIDER and not s.is_dev:
        raise AppException(503, "DEPENDENCY_UNAVAILABLE", "Text messages are not set up yet", "សេវាសារមិនទាន់រួចរាល់")
    dest, now = vault.keyed("phone", phone), clock.now()
    await write_lock(db)
    recent = (
        await db.execute(select(Challenge.issued_at).where(Challenge.destination_hash == dest, Challenge.issued_at > now - timedelta(seconds=60)).order_by(Challenge.issued_at))
    ).scalars().all()
    if len(recent) >= s.OTP_MAX_PER_MINUTE:
        raise rate_limited("Too many codes requested. Please wait a moment.", max(1, 60 - int((now - recent[0]).total_seconds())))
    code = vault.otp_code()
    row = Challenge(id=uuid.uuid4(), destination_hash=dest, destination_cipher=vault.encrypt(phone), verifier_hash="", purpose=payload.purpose,
                    issued_at=now, expires_at=now + timedelta(seconds=s.OTP_TTL), tries=0)
    row.verifier_hash = vault.keyed("otp", str(row.id), code)
    db.add(row)
    await db.commit()
    data = {"challenge_id": str(row.id), "expires_at": row.expires_at.isoformat()}
    if s.is_dev:
        data["dev_code"] = code  # never present outside development and tests
    return ok(data)


async def _consume(db: AsyncSession, challenge_id: uuid.UUID, code: str, purpose: str) -> str:
    """Use a code once and return its phone number. Expired, used or locked codes are never consumed."""
    bad = unauthorized("CODE_INVALID", "This code is wrong or has expired")
    try:
        c = await lock(db, Challenge, challenge_id)
    except AppException:
        raise bad
    if c.purpose != purpose or c.used_at is not None or c.expires_at <= clock.now():
        raise bad
    if c.tries >= get_settings().OTP_MAX_TRIES:
        raise unauthorized("CODE_LOCKED", "Too many wrong attempts. Request a new code.")
    if not vault.same(c.verifier_hash, vault.keyed("otp", str(c.id), code)):
        c.tries += 1
        await db.commit()
        raise bad
    c.used_at = clock.now()
    return vault.decrypt(c.destination_cipher)


async def _identity(db: AsyncSession, provider: str, subject: str, phone: Optional[str] = None, name: Optional[str] = None) -> Identity:
    """One row per verified subject, also when two verifications race (FR-001)."""
    find = select(Identity).where(Identity.provider == provider, Identity.subject_hash == vault.keyed(provider, subject))
    row = (await db.execute(find)).scalar_one_or_none()
    if row is None:
        try:
            async with db.begin_nested():
                row = Identity(id=uuid.uuid4(), provider=provider, subject_hash=vault.keyed(provider, subject), phone_cipher=vault.encrypt(phone) if phone else None,
                               display_name=name, language="km", active=True)
                db.add(row)
                await db.flush()
        except IntegrityError:
            row = (await db.execute(find)).scalar_one()
    if not row.active:
        raise unauthorized("SESSION_EXPIRED", "This account is disabled")
    return row


@router.post("/auth/verify")
async def verify_code(payload: VerifyIn, request: Request, db: AsyncSession = Depends(get_db)):
    """API-002."""
    phone = await _consume(db, payload.challenge_id, payload.code, "LOGIN")
    identity = await _identity(db, "PHONE", phone, phone=phone)
    data = await _open_session(db, identity, request)
    await db.commit()
    return ok(data)


def check_launch(init_data: str, bot_token: str) -> dict:
    """Telegram's documented Mini App check: HMAC over the sorted fields, then freshness (FR-003, IF-T01)."""
    fields = dict(parse_qsl(init_data, keep_blank_values=True))
    given = fields.pop("hash", "")
    text = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, text.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), given.encode()):
        raise unauthorized("LAUNCH_INVALID", "Telegram sign-in could not be verified")
    try:
        age = clock.now().timestamp() - int(fields.get("auth_date", "0"))
        user = json.loads(fields.get("user", "{}"))
    except ValueError:
        raise unauthorized("LAUNCH_INVALID", "Telegram sign-in could not be verified")
    if age > get_settings().TELEGRAM_LAUNCH_TTL or age < -30 or not user.get("id"):
        raise unauthorized("LAUNCH_EXPIRED", "Please reopen the shop from Telegram")
    return {"id": str(user["id"]), "name": " ".join(x for x in (user.get("first_name"), user.get("last_name")) if x)[:120], "hash": given}


def _bot_token() -> str:
    token = get_settings().TELEGRAM_BOT_TOKEN
    if not token:
        raise AppException(503, "DEPENDENCY_UNAVAILABLE", "Telegram is not connected yet", "Telegram មិនទាន់បានភ្ជាប់")
    return token


@router.post("/auth/telegram")
async def telegram_launch(payload: TelegramIn, request: Request, db: AsyncSession = Depends(get_db)):
    """API-003. A launch is exchanged once; repeating it reopens the same session instead of making another."""
    who = check_launch(payload.init_data, _bot_token())
    await write_lock(db)
    launch = vault.digest(who["hash"])
    old = (await db.execute(select(BuyerSession).where(BuyerSession.launch_hash == launch))).scalar_one_or_none()
    if old is not None:
        if old.revoked_at is not None:
            raise unauthorized("SESSION_EXPIRED", "Please reopen the shop from Telegram")
        secret = vault.token()
        old.refresh_hash = vault.digest(secret)
        identity = (await db.execute(select(Identity).where(Identity.id == old.identity_id))).scalar_one()
        await db.commit()
        return ok({"access_token": _access(old), "refresh_token": f"{old.id}.{secret}", "session_id": str(old.id), "subject_id": str(identity.primary_id or identity.id)})
    identity = await _identity(db, "TELEGRAM", who["id"], name=who["name"])
    data = await _open_session(db, identity, request, launch)
    await db.commit()
    return ok(data)


@router.post("/auth/link")
async def link_channel(payload: LinkIn, buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    """API-004. Both channels must be proven: this session is the first proof, the code or launch is the second (FR-004)."""
    if buyer.identity is None:
        raise unauthorized("SESSION_EXPIRED", "Verify your phone or open the shop in Telegram first")
    if payload.challenge_id and payload.code:
        phone = await _consume(db, payload.challenge_id, payload.code, "LINK")
        other = await _identity(db, "PHONE", phone, phone=phone)
    elif payload.init_data:
        who = check_launch(payload.init_data, _bot_token())
        await write_lock(db)
        other = await _identity(db, "TELEGRAM", who["id"], name=who["name"])
    else:
        raise unprocessable("INVALID_INPUT", "Send a phone code or a Telegram launch as proof")
    root = buyer.identity.primary_id or buyer.identity.id
    if other.id != root and other.primary_id != root:
        has_links = (await db.execute(select(func.count(Identity.id)).where(Identity.primary_id == other.id))).scalar()
        if other.primary_id is not None or has_links or other.provider == buyer.identity.provider:
            raise conflict("ALREADY_LINKED", "That account is already linked to someone else", "គណនីនេះបានភ្ជាប់រួចហើយ")
        other.primary_id = root
    await db.commit()
    return ok({"subject_id": str(root), "linked": True})


@router.post("/auth/buyer/refresh")
async def refresh_buyer(payload: RefreshIn, db: AsyncSession = Depends(get_db)):
    sid, _, secret = payload.refresh_token.partition(".")
    try:
        row = await lock(db, BuyerSession, uuid.UUID(sid), "Session")
    except (ValueError, AppException):
        raise unauthorized("SESSION_EXPIRED", "Please verify again")
    if row.revoked_at is not None or row.expires_at <= clock.now():
        raise unauthorized("SESSION_EXPIRED", "Please verify again")
    if not vault.same(row.refresh_hash, vault.digest(secret)):
        row.revoked_at = clock.now()  # a rotated token came back: end the family
        await db.commit()
        raise unauthorized("SESSION_EXPIRED", "Please verify again")
    fresh = vault.token()
    row.refresh_hash = vault.digest(fresh)
    await db.commit()
    return ok({"access_token": _access(row), "refresh_token": f"{row.id}.{fresh}", "session_id": str(row.id)})


@router.get("/auth/buyer/me")
async def buyer_me(buyer: Buyer = Depends(get_buyer)):
    i = buyer.identity
    phone = vault.decrypt(i.phone_cipher) if i is not None and i.phone_cipher else None
    return ok({"verified": i is not None, "provider": i.provider if i else None, "name": i.display_name if i else None,
               "phone": f"{phone[:6]}•••{phone[-2:]}" if phone else None, "session_id": str(buyer.session_id) if buyer.session_id else None})


@router.post("/sessions/{session_id}/revoke")
async def revoke_session(session_id: uuid.UUID, request: Request, who: CurrentUser | Buyer = Depends(get_principal), db: AsyncSession = Depends(get_db)):
    """API-005. Ends only the named session family (BR-01A)."""
    row = (await db.execute(select(BuyerSession).where(BuyerSession.id == session_id))).scalar_one_or_none()
    if row is not None:
        owner = isinstance(who, Buyer) and f"id:{row.identity_id}" in who.refs
        if not owner and not (isinstance(who, CurrentUser) and who.has_permission("users", "manage")):
            raise not_found("Session")
        row = await lock(db, BuyerSession, session_id, "Session")
        row.revoked_at = row.revoked_at or clock.now()
    else:  # a staff session: the id is one refresh token of its family
        staff = (await db.execute(select(RefreshToken).where(RefreshToken.id == session_id))).scalar_one_or_none()
        if staff is None or not isinstance(who, CurrentUser) or (staff.user_id != who.id and not who.has_permission("users", "manage")):
            raise not_found("Session")
        for t in (await db.execute(select(RefreshToken).where(RefreshToken.family_id == staff.family_id))).scalars():
            t.revoked = True
    if isinstance(who, CurrentUser):
        await audit(db, request, who, "REVOKE", "Session", session_id)
    await db.commit()
    return ok({"revoked": True, "id": str(session_id)})


@router.post("/auth/register-owner", status_code=201)
async def register_owner(payload: OwnerSignupIn, db: AsyncSession = Depends(get_db)):
    """A verified phone can open an owner account. It can only draft an application until a reviewer approves it."""
    problem = validate_password_strength(payload.password)
    if problem:
        raise unprocessable("ERR_VALIDATION_FAILED", problem)
    if (await db.execute(select(User.id).where((User.username == payload.username) | (User.email == payload.email)))).first():
        raise conflict("ERR_DUPLICATE", "That username or email is already in use", "ឈ្មោះ ឬអ៊ីមែលនេះត្រូវបានប្រើរួចហើយ")
    phone = await _consume(db, payload.challenge_id, payload.code, "OWNER_SIGNUP")
    role = (await db.execute(select(Role).where(Role.code == "MERCHANT_OWNER"))).scalar_one()
    user = User(username=payload.username, email=payload.email, password_hash=hash_password(payload.password), full_name_en=payload.full_name_en,
                full_name_km=payload.full_name_km, phone=phone, role_id=role.id, preferred_lang="km")
    db.add(user)
    await db.commit()
    return ok({"id": str(user.id), "username": user.username})
