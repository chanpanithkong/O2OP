"""Request principals: console staff (duty grants) and storefront buyers (guest or verified)."""
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional
import hashlib
import uuid
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import and_, false, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.exceptions import AppException, denied, forbidden, unauthorized
from app.core.rbac import BUSINESS_MODULES, GLOBAL_MODULES
from app.core.security import decode_token
from app.models.auth import RefreshToken, Role, RolePermission, User
from app.models.identity import BuyerSession, Grant, Identity
from app.services import clock

bearer_scheme = HTTPBearer(auto_error=False)
ACTIONS = ("view", "create", "update", "delete", "approve", "reject", "process", "reverse", "cancel", "export", "manage")
Perms = Dict[str, Dict[str, bool]]


@dataclass
class Duty:
    shop_id: uuid.UUID
    outlet_id: Optional[uuid.UUID]  # None = every outlet of the shop
    role: str
    perms: Perms

    def covers(self, shop_id: uuid.UUID, outlet_id: Optional[uuid.UUID]) -> bool:
        return self.shop_id == shop_id and (self.outlet_id is None or self.outlet_id == outlet_id)


def _flags(p: RolePermission) -> Dict[str, bool]:
    return {f"can_{a}": bool(getattr(p, f"can_{a}")) for a in ACTIONS}


def _has(perms: Perms, module: str, action: str) -> bool:
    mod = perms.get(module) or {}
    return bool(mod.get("can_manage") or mod.get(f"can_{action}"))


async def effective_access(db: AsyncSession, user: User) -> tuple[List[Duty], Perms]:
    """Active duties plus the merged permission map used by the first gate and by the console menu."""
    now = clock.now()
    grants = (
        await db.execute(
            select(Grant).where(
                Grant.user_id == user.id,
                Grant.revoked_at.is_(None),
                Grant.start_at <= now,
                or_(Grant.end_at.is_(None), Grant.end_at > now),
            )
        )
    ).scalars().all()
    codes = {g.role for g in grants}
    by_role: Dict[str, Perms] = {c: {} for c in codes}
    if codes:
        rows = await db.execute(select(Role.code, RolePermission).join(RolePermission, RolePermission.role_id == Role.id).where(Role.code.in_(codes)))
        for code, p in rows.all():
            if p.module in BUSINESS_MODULES or p.module == "reports":  # reports: scope only, see below
                by_role[code][p.module] = _flags(p)
    duties = [Duty(g.shop_id, g.outlet_id, g.role, by_role[g.role]) for g in grants]

    merged: Perms = {p.module: _flags(p) for p in user.role.permissions if p.module in GLOBAL_MODULES}
    for perms in by_role.values():
        for mod, flags in perms.items():
            if mod not in BUSINESS_MODULES:  # a duty limits which shops a report covers; the user's own role still opens the screen
                continue
            have = merged.setdefault(mod, {f"can_{a}": False for a in ACTIONS})
            for k, v in flags.items():
                have[k] = have[k] or v
    return duties, merged


class CurrentUser:
    def __init__(self, user: User, duties: List[Duty], permissions: Perms, family_id: str):
        self.user = user
        self.id: uuid.UUID = user.id
        self.username: str = user.username
        self.role_code: str = user.role.code
        self.duties = duties
        self.permissions = permissions
        self.family_id = family_id

    @property
    def ref(self) -> str:
        return f"staff:{self.id}"

    def has_permission(self, module: str, action: str) -> bool:
        return _has(self.permissions, module, action)

    def allowed(self, shop_id: uuid.UUID, outlet_id: Optional[uuid.UUID], module: str, action: str) -> bool:
        """Is there one active duty that covers this outlet and carries the permission?"""
        return any(d.covers(shop_id, outlet_id) and _has(d.perms, module, action) for d in self.duties)

    def require(self, shop_id: uuid.UUID, outlet_id: Optional[uuid.UUID], module: str, action: str, what: str = "Record") -> None:
        """Second gate on every merchant object: 404 outside the caller's scope, 403 inside it without the duty."""
        if self.allowed(shop_id, outlet_id, module, action):
            return
        in_scope = any(d.covers(shop_id, outlet_id) for d in self.duties)
        raise denied(self, module, action, shop_id, conceal=None if in_scope else what)

    def shop_filter(self, column, module: str, action: str = "view"):
        """SQL condition for shop-wide records: the shops where one of the caller's duties carries the permission."""
        return column.in_({d.shop_id for d in self.duties if _has(d.perms, module, action)})

    def record_filter(self, shop_col, outlet_col, module: str, action: str = "view"):
        """SQL condition for records of a shop that may name an outlet. An outlet duty sees only its own outlet's; pass None when there is no outlet."""
        conds = []
        for d in self.duties:
            if _has(d.perms, module, action):
                if d.outlet_id is None:
                    conds.append(shop_col == d.shop_id)
                elif outlet_col is not None:
                    conds.append(and_(shop_col == d.shop_id, outlet_col == d.outlet_id))
        return or_(*conds) if conds else false()

    def outlet_filter(self, outlet_model, module: str, action: str = "view"):
        """SQL condition that limits a query to outlets the caller may use for this module."""
        conds = []
        for d in self.duties:
            if _has(d.perms, module, action):
                conds.append(outlet_model.id == d.outlet_id if d.outlet_id else outlet_model.shop_id == d.shop_id)
        return or_(*conds) if conds else outlet_model.id.is_(None)


@dataclass
class Buyer:
    """Storefront principal. `ref` owns new records; `refs` are all the records this caller may read."""

    ref: str
    refs: List[str]
    identity: Optional[Identity] = None
    session_id: Optional[uuid.UUID] = None

    @property
    def channel(self) -> str:
        return "TELEGRAM" if self.identity is not None and self.identity.provider == "TELEGRAM" else "WEB"


async def _staff_from_payload(payload: dict, db: AsyncSession) -> CurrentUser:
    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError:
        raise unauthorized("ERR_TOKEN_EXPIRED", "Malformed subject claim")
    family = str(payload.get("family") or "")
    live = (await db.execute(select(RefreshToken.id).where(RefreshToken.family_id == family, RefreshToken.revoked == False).limit(1))).first()  # noqa: E712
    if live is None:
        raise unauthorized("ERR_TOKEN_EXPIRED", "Session has ended")
    user = (
        await db.execute(select(User).options(selectinload(User.role).selectinload(Role.permissions)).where(User.id == user_id))
    ).scalar_one_or_none()
    if not user or not user.is_active:
        raise unauthorized("ERR_TOKEN_EXPIRED", "User account inactive or missing")
    duties, perms = await effective_access(db, user)
    return CurrentUser(user, duties, perms, family)


async def _buyer_from(payload: Optional[dict], guest_token: Optional[str], db: AsyncSession) -> Buyer:
    refs: List[str] = []
    identity: Optional[Identity] = None
    session_id: Optional[uuid.UUID] = None
    if payload is not None:
        session_id = uuid.UUID(payload["sid"])
        row = (
            await db.execute(select(BuyerSession, Identity).join(Identity, Identity.id == BuyerSession.identity_id).where(BuyerSession.id == session_id))
        ).first()
        if row is None or row[0].revoked_at is not None or row[0].expires_at <= clock.now() or not row[1].active:
            raise unauthorized("SESSION_EXPIRED", "Please verify again")
        identity = row[1]
        root = identity.primary_id or identity.id
        linked = (await db.execute(select(Identity.id).where(Identity.primary_id == root))).scalars().all()
        refs = [f"id:{root}"] + [f"id:{i}" for i in linked]
    if guest_token:
        if len(guest_token) < 40:
            raise unauthorized("SESSION_EXPIRED", "Invalid guest session")
        refs.append("guest:" + hashlib.sha256(guest_token.encode()).hexdigest())
    if not refs:
        raise unauthorized("SESSION_EXPIRED", "A storefront session is required")
    return Buyer(ref=refs[0], refs=refs, identity=identity, session_id=session_id)


def _decode(credentials: Optional[HTTPAuthorizationCredentials]) -> Optional[dict]:
    if credentials is None or not credentials.credentials:
        return None
    try:
        payload = decode_token(credentials.credentials)
    except Exception:
        raise unauthorized("ERR_TOKEN_EXPIRED", "Invalid or expired access token")
    if not payload.get("sub"):
        raise unauthorized("ERR_TOKEN_EXPIRED", "Invalid token")
    return payload


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    payload = _decode(credentials)
    if payload is None or payload.get("type") != "access":
        raise unauthorized("ERR_TOKEN_EXPIRED", "Missing staff access token")
    return await _staff_from_payload(payload, db)


async def get_buyer(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_guest_token: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> Buyer:
    payload = _decode(credentials)
    if payload is not None and payload.get("type") != "buyer":
        raise unauthorized("SESSION_EXPIRED", "A storefront session is required")
    return await _buyer_from(payload, x_guest_token, db)


async def get_verified_buyer(buyer: Buyer = Depends(get_buyer)) -> Buyer:
    """A buyer who proved a phone or Telegram account; an anonymous guest is not enough."""
    if buyer.identity is None:
        raise unauthorized("VERIFICATION_REQUIRED", "Verify your phone or open the shop in Telegram first")
    return buyer


async def get_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_guest_token: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser | Buyer:
    """For the few endpoints the SRS opens to both the order owner and assigned staff."""
    payload = _decode(credentials)
    if payload is not None and payload.get("type") == "access":
        return await _staff_from_payload(payload, db)
    return await _buyer_from(payload if payload and payload.get("type") == "buyer" else None, x_guest_token, db)


def require_permission(module: str, action: str) -> Callable[..., CurrentUser]:
    """First gate. Merchant objects additionally need `current_user.require(...)` with their own outlet."""

    async def _checker(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not current_user.has_permission(module, action):
            raise denied(current_user, module, action, None)
        return current_user

    return _checker


def resolve_branch_id(request: Request, explicit_branch_id: Optional[uuid.UUID] = None) -> Optional[uuid.UUID]:
    """Outlet picked in the console top bar (X-Branch-Id header)."""
    if explicit_branch_id is not None:
        return explicit_branch_id
    raw = (request.headers.get("X-Branch-Id") or "").strip()
    try:
        return uuid.UUID(raw) if raw else None
    except ValueError:
        return None


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


__all__ = ["AppException", "Buyer", "CurrentUser", "forbidden", "get_buyer", "get_current_user", "get_principal", "get_verified_buyer", "require_permission"]
