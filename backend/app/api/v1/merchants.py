"""M02: merchant applications, shops, outlets and their setup, staff duties, settlement receivers."""
from datetime import datetime
import re
from typing import Any, Dict, List, Literal, Optional
import uuid
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import CurrentUser, get_current_user, require_permission
from app.core.exceptions import conflict, forbidden, not_found, unprocessable
from app.core.rbac import DUTY_ROLES
from app.core.security import hash_password, validate_password_strength
from app.models.auth import Role, User
from app.models.catalog import Price, Product, Sku
from app.models.identity import Grant
from app.models.merchant import DiningTable, Merchant, MerchantDecision, Outlet, ReceiverProfile, Shop
from app.models.money import Terminal
from app.models.orders import Station
from app.schemas.common import ok
from app.services import clock, vault
from app.services.common import assert_transition
from app.services.pricing import DAYS
from app.services.tx import audit, check_version, lock, write_lock

router = APIRouter(tags=["Merchant setup"])
STATES = {
    "DRAFT": ["SUBMITTED"], "REJECTED": ["SUBMITTED"], "SUBMITTED": ["APPROVED", "REJECTED"],
    "APPROVED": ["ACTIVE", "SUSPENDED"], "ACTIVE": ["SUSPENDED"], "SUSPENDED": ["ACTIVE"],
}
SLUG = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,48}[a-z0-9])$")
RESERVED = {"admin", "api", "login", "new", "shop", "shops", "www", "support", "kampushop"}


class MerchantIn(BaseModel):
    legal_name: str = Field(..., min_length=2, max_length=200)
    display_name_km: str = Field(default="", max_length=200)
    display_name_en: str = Field(default="", max_length=200)
    vertical: Literal["CAFE", "RESTAURANT", "MINIMART", "APPAREL", "PHARMACY"] = "CAFE"
    tax_id: Optional[str] = Field(default=None, max_length=40)
    contact_phone: str = Field(default="", max_length=20)


class MerchantPatch(MerchantIn):
    version: int


class DecisionIn(BaseModel):
    version: int
    decision: Literal["APPROVE", "REJECT", "SUSPEND", "REINSTATE"]
    reason: str = Field(..., min_length=3, max_length=500)


class ShopIn(BaseModel):
    merchant_id: uuid.UUID
    slug: str = Field(..., max_length=60)
    name_km: str = Field(..., min_length=1, max_length=150)
    name_en: str = Field(..., min_length=1, max_length=150)
    accent: str = Field(default="#0f766e", pattern=r"^#[0-9a-fA-F]{6}$")


class OutletIn(BaseModel):
    shop_id: uuid.UUID
    code: str = Field(..., pattern=r"^[A-Z0-9]{2,12}$")
    name_km: str = Field(default="", max_length=150)
    name_en: str = Field(default="", max_length=150)
    province: str = Field(..., min_length=2, max_length=80)
    khan: str = Field(..., min_length=1, max_length=80)
    sangkat: str = Field(..., min_length=1, max_length=80)
    address: str = Field(default="", max_length=300)
    phone: str = Field(default="", max_length=30)
    hours: Dict[str, List[str]] = Field(default_factory=lambda: {d: ["07:00", "21:00"] for d in DAYS})
    cutoff_minutes: int = Field(default=0, ge=0, le=240)
    modes: List[Literal["TABLE", "PICKUP", "DELIVERY"]] = Field(default_factory=lambda: ["PICKUP"])
    currency: Literal["KHR", "USD"] = "KHR"
    counter_tender: bool = True

    @field_validator("hours")
    @classmethod
    def _hours(cls, v):
        for day, span in v.items():
            if day not in DAYS or len(span) != 2 or not all(re.match(r"^([01]\d|2[0-3]):[0-5]\d$|^24:00$", x) for x in span) or span[0] >= span[1]:
                raise ValueError("Hours look like {'mon': ['07:00', '21:00']}; leave a day out to stay closed")
        return v


class OutletPatch(BaseModel):
    version: int
    name_km: Optional[str] = Field(default=None, max_length=150)
    name_en: Optional[str] = Field(default=None, max_length=150)
    address: Optional[str] = Field(default=None, max_length=300)
    phone: Optional[str] = Field(default=None, max_length=30)
    hours: Optional[Dict[str, List[str]]] = None
    cutoff_minutes: Optional[int] = Field(default=None, ge=0, le=240)
    modes: Optional[List[Literal["TABLE", "PICKUP", "DELIVERY"]]] = None
    counter_tender: Optional[bool] = None

    _hours = field_validator("hours")(lambda v: OutletIn._hours(v) if v is not None else None)


class ReasonIn(BaseModel):
    reason: str = Field(..., min_length=3, max_length=300)


class GrantIn(BaseModel):
    user_id: uuid.UUID
    shop_id: uuid.UUID
    outlet_id: Optional[uuid.UUID] = None
    role: str
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None


class StaffIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name_en: str = Field(..., min_length=2, max_length=120)
    full_name_km: Optional[str] = Field(default=None, max_length=120)
    phone: str = Field(..., pattern=r"^(\+855|0)[1-9][0-9]{7,8}$")
    role: str
    outlet_id: Optional[uuid.UUID] = None
    end_at: Optional[datetime] = None


class ReceiverIn(BaseModel):
    account_ref: str = Field(..., min_length=3, max_length=80)
    payee_name: str = Field(..., min_length=2, max_length=25, pattern=r"^[\x20-\x7E]+$")  # shown by bank apps
    currencies: List[Literal["KHR", "USD"]] = Field(..., min_length=1)


class ReceiverDecisionIn(BaseModel):
    version: int
    approve: bool
    reason: str = Field(..., min_length=3, max_length=300)


class StationIn(BaseModel):
    code: str = Field(..., pattern=r"^[A-Z0-9-]{2,12}$")
    name_km: str = Field(default="", max_length=80)
    name_en: str = Field(default="", max_length=80)
    kind: Literal["KITCHEN", "BAR", "PACKING"]
    categories: List[str] = Field(default_factory=list)


class LabelIn(BaseModel):
    label: str = Field(..., min_length=1, max_length=20)


class TerminalIn(BaseModel):
    device_ref: str = Field(..., min_length=2, max_length=40)
    printer_profile: Literal["80MM", "58MM", "NONE"] = "80MM"


# ---------------------------------------------------------------------------------------------- loaders
async def shop_for(db: AsyncSession, user: CurrentUser, shop_id: uuid.UUID, module: str, action: str) -> Shop:
    shop = (await db.execute(select(Shop).where(Shop.id == shop_id))).scalar_one_or_none()
    if shop is None:
        raise not_found("Shop")
    user.require(shop.id, None, module, action, "Shop")
    return shop


async def outlet_for(db: AsyncSession, user: CurrentUser, outlet_id: uuid.UUID, module: str, action: str) -> Outlet:
    outlet = (await db.execute(select(Outlet).where(Outlet.id == outlet_id))).scalar_one_or_none()
    if outlet is None:
        raise not_found("Outlet")
    user.require(outlet.shop_id, outlet.id, module, action, "Outlet")
    return outlet


def merchant_view(m: Merchant) -> Dict[str, Any]:
    return {"id": str(m.id), "owner_id": str(m.owner_id), "legal_name": m.legal_name, "display_name_km": m.display_name_km, "display_name_en": m.display_name_en,
            "vertical": m.vertical, "tax_id": m.tax_id, "contact_phone": m.contact_phone, "state": m.application_state, "version": m.version,
            "decision_at": m.decision_at.isoformat() if m.decision_at else None, "created_at": m.created_at.isoformat()}


def shop_view(s: Shop) -> Dict[str, Any]:
    return {"id": str(s.id), "merchant_id": str(s.merchant_id), "slug": s.slug, "name_km": s.name_km, "name_en": s.name_en, "accent": (s.theme or {}).get("accent"),
            "publication": s.publication, "url": f"{get_settings().PUBLIC_URL}/s/{s.slug}", "telegram_ref": s.telegram_ref, "version": s.version}


def outlet_view(o: Outlet) -> Dict[str, Any]:
    return {"id": str(o.id), "shop_id": str(o.shop_id), "code": o.code, "name_km": o.name_km, "name_en": o.name_en, "province": o.province, "khan": o.khan,
            "sangkat": o.sangkat, "address": o.address, "phone": o.phone, "hours": o.hours, "cutoff_minutes": o.cutoff_minutes, "modes": o.modes,
            "currency": o.currency, "counter_tender": o.counter_tender, "paused": o.paused, "pause_reason": o.pause_reason, "version": o.version}


# ---------------------------------------------------------------------------------------------- merchants
@router.get("/merchants")
async def list_merchants(state: Optional[str] = None, user: CurrentUser = Depends(require_permission("merchants", "view")), db: AsyncSession = Depends(get_db)):
    """Reviewers see every application, owners only their own."""
    stmt = select(Merchant).order_by(Merchant.created_at.desc())
    if not user.has_permission("merchants", "approve"):
        stmt = stmt.where(Merchant.owner_id == user.id)
    if state:
        stmt = stmt.where(Merchant.application_state == state.upper())
    rows = (await db.execute(stmt.limit(200))).scalars().all()
    decisions = (await db.execute(select(MerchantDecision).where(MerchantDecision.merchant_id.in_([m.id for m in rows])).order_by(MerchantDecision.created_at))).scalars().all()
    out = []
    for m in rows:
        history = [{"decision": d.decision, "reason": d.reason, "version": d.reviewed_version, "at": d.created_at.isoformat()} for d in decisions if d.merchant_id == m.id]
        out.append({**merchant_view(m), "decisions": history})
    return ok(out, total=len(out))


@router.post("/merchants", status_code=201)
async def create_merchant(payload: MerchantIn, request: Request, user: CurrentUser = Depends(require_permission("merchants", "create")), db: AsyncSession = Depends(get_db)):
    """API-006: a draft the owner can leave and come back to (FR-006)."""
    m = Merchant(owner_id=user.id, created_by=user.id, application_state="DRAFT", version=1, **payload.model_dump())
    db.add(m)
    await db.flush()
    await audit(db, request, user, "CREATE", "Merchant", m.id, new=payload.model_dump())
    await db.commit()
    return ok(merchant_view(m))


async def _own_merchant(db: AsyncSession, user: CurrentUser, merchant_id: uuid.UUID) -> Merchant:
    m = await lock(db, Merchant, merchant_id, "Merchant")
    if m.owner_id != user.id:
        raise not_found("Merchant")
    return m


@router.patch("/merchants/{merchant_id}")
async def update_merchant(merchant_id: uuid.UUID, payload: MerchantPatch, request: Request, user: CurrentUser = Depends(require_permission("merchants", "update")), db: AsyncSession = Depends(get_db)):
    m = await _own_merchant(db, user, merchant_id)
    check_version(m, payload.version)
    if m.application_state not in ("DRAFT", "REJECTED"):
        raise conflict("INVALID_STATUS_TRANSITION", "This application can no longer be edited", "ពាក្យស្នើនេះមិនអាចកែបានទៀតទេ")
    old = merchant_view(m)
    for k, v in payload.model_dump(exclude={"version"}).items():
        setattr(m, k, v)
    m.version += 1
    await audit(db, request, user, "UPDATE", "Merchant", m.id, old=old, new=payload.model_dump())
    await db.commit()
    return ok(merchant_view(m))


@router.post("/merchants/{merchant_id}/submit")
async def submit_merchant(merchant_id: uuid.UUID, request: Request, user: CurrentUser = Depends(require_permission("merchants", "update")), db: AsyncSession = Depends(get_db)):
    m = await _own_merchant(db, user, merchant_id)
    if not (m.display_name_km and m.display_name_en and m.contact_phone):
        raise unprocessable("INCOMPLETE", "Fill in both display names and a contact phone before submitting", "សូមបំពេញឈ្មោះទាំងពីរភាសា និងលេខទូរសព្ទ")
    assert_transition(STATES, m.application_state, "SUBMITTED", "Application")
    m.application_state, m.version = "SUBMITTED", m.version + 1
    await audit(db, request, user, "SUBMIT", "Merchant", m.id)
    await db.commit()
    return ok(merchant_view(m))


@router.post("/merchants/{merchant_id}/decision")
async def decide_merchant(merchant_id: uuid.UUID, payload: DecisionIn, request: Request, user: CurrentUser = Depends(require_permission("merchants", "approve")), db: AsyncSession = Depends(get_db)):
    """API-007: screening of one exact version, kept forever (FR-007)."""
    m = await lock(db, Merchant, merchant_id, "Merchant")
    if m.owner_id == user.id:
        raise forbidden("You cannot review your own application")
    check_version(m, payload.version)
    target = {"APPROVE": "APPROVED", "REJECT": "REJECTED", "SUSPEND": "SUSPENDED", "REINSTATE": "ACTIVE"}[payload.decision]
    if payload.decision == "REINSTATE" and m.application_state != "SUSPENDED":
        raise conflict("INVALID_STATUS_TRANSITION", "Only a suspended merchant can be reinstated")
    assert_transition(STATES, m.application_state, target, "Application")
    db.add(MerchantDecision(merchant_id=m.id, reviewed_version=m.version, decision=payload.decision, reason=payload.reason, reviewer_id=user.id, snapshot=merchant_view(m)))
    was = m.application_state
    m.application_state, m.reviewer_id, m.decision_at, m.version = target, user.id, clock.now(), m.version + 1
    await audit(db, request, user, payload.decision, "Merchant", m.id, old={"state": was}, new={"state": target}, reason=payload.reason)
    await db.commit()
    return ok(merchant_view(m))


# ---------------------------------------------------------------------------------------------- shops
@router.get("/shops")
async def list_shops(user: CurrentUser = Depends(require_permission("shops", "view")), db: AsyncSession = Depends(get_db)):
    ids = {d.shop_id for d in user.duties}
    shops = (await db.execute(select(Shop).where(Shop.id.in_(ids)).order_by(Shop.slug))).scalars().all()
    outlets = (await db.execute(select(Outlet).where(user.outlet_filter(Outlet, "shops")).order_by(Outlet.code))).scalars().all()
    return ok([{**shop_view(s), "outlets": [outlet_view(o) for o in outlets if o.shop_id == s.id]} for s in shops])


@router.post("/shops", status_code=201)
async def create_shop(payload: ShopIn, request: Request, user: CurrentUser = Depends(require_permission("merchants", "create")), db: AsyncSession = Depends(get_db)):
    """API-008: one owner per slug, even when two claims race (FR-008)."""
    slug = payload.slug.strip().lower()
    if not SLUG.match(slug) or slug in RESERVED:
        raise unprocessable("INVALID_SLUG", "Use 3 to 50 small letters, numbers or dashes", "សូមប្រើអក្សរតូច លេខ ឬសញ្ញា -")
    m = await _own_merchant(db, user, payload.merchant_id)
    if m.application_state not in ("APPROVED", "ACTIVE"):
        raise conflict("MERCHANT_NOT_APPROVED", "The merchant application must be approved first", "ពាក្យស្នើត្រូវបានអនុម័តជាមុនសិន")
    shop = Shop(id=uuid.uuid4(), merchant_id=m.id, slug=slug, telegram_ref=f"shop_{slug.replace('-', '_')}_{uuid.uuid4().hex[:6]}", name_km=payload.name_km, name_en=payload.name_en,
                theme={"accent": payload.accent}, publication="DRAFT", version=1, created_by=user.id)
    db.add(shop)
    try:
        await db.flush()
    except IntegrityError:
        raise conflict("SLUG_TAKEN", "That shop address is already taken", "អាសយដ្ឋានហាងនេះមានគេប្រើហើយ")
    db.add(Grant(user_id=user.id, shop_id=shop.id, role="MERCHANT_OWNER", start_at=clock.now(), version=1))
    await audit(db, request, user, "CREATE", "Shop", shop.id, shop.id, new={"slug": slug})
    await db.commit()
    return ok(shop_view(shop))


async def readiness(db: AsyncSession, shop: Shop) -> Dict[str, Any]:
    """The activation gate (FR-014). A missing receiver only turns KHQR off."""
    m = (await db.execute(select(Merchant).where(Merchant.id == shop.merchant_id))).scalar_one()
    outlets = (await db.execute(select(Outlet).where(Outlet.shop_id == shop.id))).scalars().all()
    ids = [o.id for o in outlets]
    priced = (
        await db.execute(
            select(func.count(Sku.id.distinct())).join(Price, Price.sku_id == Sku.id).join(Product, Product.id == Sku.product_id)
            .where(Sku.shop_id == shop.id, Sku.active == True, Sku.sellable == True, Product.visibility == "VISIBLE", Price.outlet_id.in_(ids))  # noqa: E712
        )
    ).scalar() or 0
    receivers = set((await db.execute(select(ReceiverProfile.outlet_id).where(ReceiverProfile.outlet_id.in_(ids), ReceiverProfile.state == "ACTIVE"))).scalars())
    checks = [
        {"key": "merchant", "label": "Merchant approved", "ok": m.application_state in ("APPROVED", "ACTIVE")},
        {"key": "outlet", "label": "At least one branch", "ok": bool(outlets)},
        {"key": "items", "label": "Priced items on the menu", "ok": priced > 0},
        {"key": "tender", "label": "A way to pay", "ok": any(o.counter_tender or o.id in receivers for o in outlets)},
    ]
    return {"ready": all(c["ok"] for c in checks), "checks": checks, "khqr": {o.code: o.id in receivers for o in outlets}}


@router.get("/shops/{shop_id}/readiness")
async def shop_readiness(shop_id: uuid.UUID, user: CurrentUser = Depends(require_permission("shops", "view")), db: AsyncSession = Depends(get_db)):
    return ok(await readiness(db, await shop_for(db, user, shop_id, "shops", "view")))


@router.post("/shops/{shop_id}/publish")
async def publish_shop(shop_id: uuid.UUID, request: Request, user: CurrentUser = Depends(require_permission("shops", "manage")), db: AsyncSession = Depends(get_db)):
    shop = await shop_for(db, user, shop_id, "shops", "manage")
    r = await readiness(db, shop)
    if not r["ready"]:
        raise conflict("NOT_READY", "Finish the remaining setup steps first", "សូមបញ្ចប់ការរៀបចំជាមុនសិន", r["checks"])
    shop = await lock(db, Shop, shop_id, "Shop")
    m = await lock(db, Merchant, shop.merchant_id, "Merchant")
    shop.publication, shop.version = "PUBLISHED", shop.version + 1
    if m.application_state == "APPROVED":
        m.application_state, m.version = "ACTIVE", m.version + 1
    await audit(db, request, user, "PUBLISH", "Shop", shop.id, shop.id)
    await db.commit()
    return ok(shop_view(shop))


# ---------------------------------------------------------------------------------------------- outlets
@router.post("/outlets", status_code=201)
async def create_outlet(payload: OutletIn, request: Request, user: CurrentUser = Depends(require_permission("shops", "create")), db: AsyncSession = Depends(get_db)):
    """API-009. A packing station is added so orders always have somewhere to go."""
    await shop_for(db, user, payload.shop_id, "shops", "create")
    o = Outlet(id=uuid.uuid4(), version=1, paused=False, stock_cursor=0, timezone="Asia/Phnom_Penh", created_by=user.id, **payload.model_dump())
    db.add(o)
    try:
        await db.flush()
    except IntegrityError:
        raise conflict("ERR_DUPLICATE", "This shop already has a branch with that code", "លេខកូដសាខានេះមានរួចហើយ")
    db.add(Station(outlet_id=o.id, code="PACK", name_en="Packing", name_km="វេចខ្ចប់", kind="PACKING", routing_rules={"categories": []}, active=True))
    await audit(db, request, user, "CREATE", "Outlet", o.id, o.shop_id, new=payload.model_dump(mode="json"))
    await db.commit()
    return ok(outlet_view(o))


@router.patch("/outlets/{outlet_id}")
async def update_outlet(outlet_id: uuid.UUID, payload: OutletPatch, request: Request, user: CurrentUser = Depends(require_permission("shops", "update")), db: AsyncSession = Depends(get_db)):
    await outlet_for(db, user, outlet_id, "shops", "update")
    o = await lock(db, Outlet, outlet_id, "Outlet")
    check_version(o, payload.version)
    old = outlet_view(o)
    changes = payload.model_dump(exclude_unset=True, exclude={"version"})
    for k, v in changes.items():
        if v is not None:
            setattr(o, k, v)
    o.version += 1
    await audit(db, request, user, "UPDATE", "Outlet", o.id, o.shop_id, old=old, new=changes)
    await db.commit()
    return ok(outlet_view(o))


@router.post("/outlets/{outlet_id}/pause")
async def pause_outlet(outlet_id: uuid.UUID, payload: ReasonIn, request: Request, user: CurrentUser = Depends(require_permission("orders", "process")), db: AsyncSession = Depends(get_db)):
    """New orders stop at once; tickets already accepted carry on (FR-015)."""
    await outlet_for(db, user, outlet_id, "orders", "process")
    o = await lock(db, Outlet, outlet_id, "Outlet")
    o.paused, o.pause_reason, o.version = True, payload.reason, o.version + 1
    await audit(db, request, user, "PAUSE", "Outlet", o.id, o.shop_id, reason=payload.reason)
    await db.commit()
    return ok(outlet_view(o))


@router.post("/outlets/{outlet_id}/reopen")
async def reopen_outlet(outlet_id: uuid.UUID, request: Request, user: CurrentUser = Depends(require_permission("shops", "update")), db: AsyncSession = Depends(get_db)):
    await outlet_for(db, user, outlet_id, "shops", "update")
    o = await lock(db, Outlet, outlet_id, "Outlet")
    o.paused, o.pause_reason, o.version = False, None, o.version + 1
    await audit(db, request, user, "REOPEN", "Outlet", o.id, o.shop_id)
    await db.commit()
    return ok(outlet_view(o))


@router.get("/outlets/{outlet_id}/setup")
async def outlet_setup(outlet_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Tables, stations, terminals and receivers of one branch. Any duty at the branch may read it; receivers need their own permission."""
    o = (await db.execute(select(Outlet).where(Outlet.id == outlet_id))).scalar_one_or_none()
    if o is None or not any(d.covers(o.shop_id, o.id) for d in user.duties):
        raise not_found("Outlet")

    async def rows(model, *order):
        return (await db.execute(select(model).where(model.outlet_id == outlet_id).order_by(*order))).scalars().all()

    receivers = await rows(ReceiverProfile, ReceiverProfile.created_at.desc()) if user.allowed(o.shop_id, o.id, "receivers", "view") else []
    return ok({
        "outlet": outlet_view(o),
        "tables": [{"id": str(t.id), "label": t.label, "active": t.active} for t in await rows(DiningTable, DiningTable.label)],
        "stations": [{"id": str(s.id), "code": s.code, "name_km": s.name_km, "name_en": s.name_en, "kind": s.kind, "categories": (s.routing_rules or {}).get("categories", []), "active": s.active} for s in await rows(Station, Station.code)],
        "terminals": [{"id": str(t.id), "device_ref": t.device_ref, "printer_profile": t.printer_profile, "revoked": t.revoked_at is not None} for t in await rows(Terminal, Terminal.device_ref)],
        "receivers": [receiver_view(r) for r in receivers],
    })


async def _add(db: AsyncSession, request: Request, user: CurrentUser, outlet: Outlet, row, entity: str, new: dict) -> str:
    db.add(row)
    try:
        await db.flush()
    except IntegrityError:
        raise conflict("ERR_DUPLICATE", f"This branch already has that {entity.lower()}", "មានរួចហើយនៅសាខានេះ")
    await audit(db, request, user, "CREATE", entity, row.id, outlet.shop_id, new=new)
    await db.commit()
    return str(row.id)


@router.post("/outlets/{outlet_id}/tables", status_code=201)
async def add_table(outlet_id: uuid.UUID, payload: LabelIn, request: Request, user: CurrentUser = Depends(require_permission("shops", "create")), db: AsyncSession = Depends(get_db)):
    o = await outlet_for(db, user, outlet_id, "shops", "create")
    label = payload.label.strip().upper()
    return ok({"id": await _add(db, request, user, o, DiningTable(outlet_id=o.id, label=label, active=True), "Table", {"label": label}), "label": label})


@router.post("/outlets/{outlet_id}/stations", status_code=201)
async def add_station(outlet_id: uuid.UUID, payload: StationIn, request: Request, user: CurrentUser = Depends(require_permission("shops", "create")), db: AsyncSession = Depends(get_db)):
    o = await outlet_for(db, user, outlet_id, "shops", "create")
    row = Station(outlet_id=o.id, code=payload.code, name_km=payload.name_km, name_en=payload.name_en, kind=payload.kind, routing_rules={"categories": payload.categories}, active=True)
    return ok({"id": await _add(db, request, user, o, row, "Station", payload.model_dump())})


@router.patch("/stations/{station_id}")
async def update_station(station_id: uuid.UUID, payload: StationIn, request: Request, user: CurrentUser = Depends(require_permission("shops", "update")), db: AsyncSession = Depends(get_db)):
    row = await lock(db, Station, station_id, "Station")
    o = await outlet_for(db, user, row.outlet_id, "shops", "update")
    row.name_km, row.name_en, row.kind, row.routing_rules = payload.name_km, payload.name_en, payload.kind, {"categories": payload.categories}
    await audit(db, request, user, "UPDATE", "Station", row.id, o.shop_id, new=payload.model_dump())
    await db.commit()
    return ok({"id": str(row.id)})


@router.post("/outlets/{outlet_id}/terminals", status_code=201)
async def add_terminal(outlet_id: uuid.UUID, payload: TerminalIn, request: Request, user: CurrentUser = Depends(require_permission("shops", "create")), db: AsyncSession = Depends(get_db)):
    o = await outlet_for(db, user, outlet_id, "shops", "create")
    return ok({"id": await _add(db, request, user, o, Terminal(outlet_id=o.id, **payload.model_dump()), "Terminal", payload.model_dump())})


@router.post("/terminals/{terminal_id}/revoke")
async def revoke_terminal(terminal_id: uuid.UUID, payload: ReasonIn, request: Request, user: CurrentUser = Depends(require_permission("shops", "update")), db: AsyncSession = Depends(get_db)):
    t = await lock(db, Terminal, terminal_id, "Terminal")
    o = await outlet_for(db, user, t.outlet_id, "shops", "update")
    t.revoked_at = t.revoked_at or clock.now()
    await audit(db, request, user, "REVOKE", "Terminal", t.id, o.shop_id, reason=payload.reason)
    await db.commit()
    return ok({"id": str(t.id), "revoked": True})


# ---------------------------------------------------------------------------------------------- receivers
def receiver_view(r: ReceiverProfile) -> Dict[str, Any]:
    ref = r.account_ref
    return {"id": str(r.id), "provider": r.provider, "account": f"{ref[:3]}•••{ref[-3:]}" if len(ref) > 6 else "•••", "payee_name": r.payee_name, "currencies": r.currencies,
            "state": r.state, "requested_by": str(r.requested_by), "version": r.version}


@router.post("/outlets/{outlet_id}/receivers", status_code=201)
async def request_receiver(outlet_id: uuid.UUID, payload: ReceiverIn, request: Request, user: CurrentUser = Depends(require_permission("receivers", "create")), db: AsyncSession = Depends(get_db)):
    """Ask for a new settlement destination. Nothing changes until someone else approves it (FR-016)."""
    o = await outlet_for(db, user, outlet_id, "receivers", "create")
    r = ReceiverProfile(outlet_id=o.id, provider=get_settings().PAYMENT_PROVIDER, state="PENDING", requested_by=user.id, version=1, **payload.model_dump())
    db.add(r)
    await db.flush()
    await audit(db, request, user, "REQUEST", "Receiver", r.id, o.shop_id, new=receiver_view(r))
    await db.commit()
    return ok(receiver_view(r))


@router.post("/receivers/{receiver_id}/decision")
async def decide_receiver(receiver_id: uuid.UUID, payload: ReceiverDecisionIn, request: Request, user: CurrentUser = Depends(require_permission("receivers", "approve")), db: AsyncSession = Depends(get_db)):
    r = await lock(db, ReceiverProfile, receiver_id, "Receiver")
    o = await outlet_for(db, user, r.outlet_id, "receivers", "approve")
    if payload.approve and r.requested_by == user.id:
        raise forbidden("Someone else must approve a change of receiving account")
    check_version(r, payload.version)
    if r.state != "PENDING":
        raise conflict("INVALID_STATUS_TRANSITION", "This request was already decided")
    if payload.approve:
        for old in (await db.execute(select(ReceiverProfile).where(ReceiverProfile.outlet_id == o.id, ReceiverProfile.state == "ACTIVE"))).scalars():
            old.state = "RETIRED"
        await db.flush()
    r.state, r.approved_by, r.version = ("ACTIVE" if payload.approve else "REJECTED"), user.id, r.version + 1
    await audit(db, request, user, "APPROVE" if payload.approve else "REJECT", "Receiver", r.id, o.shop_id, reason=payload.reason)
    await db.commit()
    return ok(receiver_view(r))


# ---------------------------------------------------------------------------------------------- duties
async def _grant(db: AsyncSession, user: CurrentUser, user_id: uuid.UUID, shop_id: uuid.UUID, outlet_id: Optional[uuid.UUID], role: str,
                 start_at: Optional[datetime], end_at: Optional[datetime]) -> Grant:
    if role not in DUTY_ROLES:
        raise unprocessable("INVALID_INPUT", "Choose one of the shop duties")
    if outlet_id and (await db.execute(select(Outlet.shop_id).where(Outlet.id == outlet_id))).scalar() != shop_id:
        raise not_found("Outlet")
    for at in (start_at, end_at):
        if at is not None and at.tzinfo is None:
            raise unprocessable("INVALID_INPUT", "Send times with a time zone")
    start = start_at or clock.now()
    if end_at and end_at <= start:
        raise unprocessable("INVALID_INPUT", "The end must be after the start")
    g = Grant(id=uuid.uuid4(), user_id=user_id, shop_id=shop_id, outlet_id=outlet_id, role=role, start_at=start, end_at=end_at, version=1, created_by=user.id)
    db.add(g)
    await db.flush()
    return g


def grant_view(g: Grant, u: User, outlet: Optional[Outlet]) -> Dict[str, Any]:
    now = clock.now()
    state = "REVOKED" if g.revoked_at else "ENDED" if g.end_at and g.end_at <= now else "SCHEDULED" if g.start_at > now else "ACTIVE"
    return {"id": str(g.id), "user_id": str(u.id), "username": u.username, "full_name_en": u.full_name_en, "full_name_km": u.full_name_km, "phone": u.phone, "role": g.role,
            "outlet_id": str(outlet.id) if outlet else None, "outlet": outlet.code if outlet else None, "start_at": g.start_at.isoformat(),
            "end_at": g.end_at.isoformat() if g.end_at else None, "state": state}


@router.get("/shops/{shop_id}/staff")
async def list_staff(shop_id: uuid.UUID, user: CurrentUser = Depends(require_permission("shops", "manage")), db: AsyncSession = Depends(get_db)):
    await shop_for(db, user, shop_id, "shops", "manage")
    rows = await db.execute(select(Grant, User, Outlet).join(User, User.id == Grant.user_id).outerjoin(Outlet, Outlet.id == Grant.outlet_id).where(Grant.shop_id == shop_id).order_by(Grant.created_at.desc()))
    return ok([grant_view(g, u, o) for g, u, o in rows.all()])


@router.post("/shops/{shop_id}/staff", status_code=201)
async def add_staff(shop_id: uuid.UUID, payload: StaffIn, request: Request, user: CurrentUser = Depends(require_permission("shops", "manage")), db: AsyncSession = Depends(get_db)):
    """A new console login with one duty in this shop."""
    await shop_for(db, user, shop_id, "shops", "manage")
    problem = validate_password_strength(payload.password)
    if problem:
        raise unprocessable("ERR_VALIDATION_FAILED", problem)
    await write_lock(db)
    if (await db.execute(select(User.id).where((User.username == payload.username) | (User.email == payload.email)))).first():
        raise conflict("ERR_DUPLICATE", "That username or email is already in use", "ឈ្មោះ ឬអ៊ីមែលនេះត្រូវបានប្រើរួចហើយ")
    if payload.role not in DUTY_ROLES:
        raise unprocessable("INVALID_INPUT", "Choose one of the shop duties")
    role = (await db.execute(select(Role).where(Role.code == payload.role))).scalar_one()
    u = User(id=uuid.uuid4(), username=payload.username, email=payload.email, password_hash=hash_password(payload.password), full_name_en=payload.full_name_en,
             full_name_km=payload.full_name_km, phone=payload.phone, role_id=role.id, created_by=user.id)
    db.add(u)
    await db.flush()
    g = await _grant(db, user, u.id, shop_id, payload.outlet_id, payload.role, None, payload.end_at)
    await audit(db, request, user, "GRANT", "Grant", g.id, shop_id, new={"user": u.username, "role": g.role, "outlet_id": g.outlet_id})
    await db.commit()
    return ok({"id": str(g.id), "user_id": str(u.id)})


@router.post("/grants", status_code=201)
async def create_grant(payload: GrantIn, request: Request, user: CurrentUser = Depends(require_permission("shops", "manage")), db: AsyncSession = Depends(get_db)):
    """API-062. Adds a duty to someone who already works in one of the owner's shops."""
    await shop_for(db, user, payload.shop_id, "shops", "manage")
    mine = [d.shop_id for d in user.duties if d.perms.get("shops", {}).get("can_manage")]
    if not (await db.execute(select(Grant.id).where(Grant.user_id == payload.user_id, Grant.shop_id.in_(mine)).limit(1))).first():
        raise not_found("Staff member")
    g = await _grant(db, user, payload.user_id, payload.shop_id, payload.outlet_id, payload.role, payload.start_at, payload.end_at)
    await audit(db, request, user, "GRANT", "Grant", g.id, payload.shop_id, new=payload.model_dump(mode="json"))
    await db.commit()
    return ok({"id": str(g.id)})


@router.post("/grants/{grant_id}/revoke")
async def revoke_grant(grant_id: uuid.UUID, payload: ReasonIn, request: Request, user: CurrentUser = Depends(require_permission("shops", "manage")), db: AsyncSession = Depends(get_db)):
    """API-063. Duties are read on every request, so the next call already fails (FR-005)."""
    g = await lock(db, Grant, grant_id, "Duty")
    await shop_for(db, user, g.shop_id, "shops", "manage")
    if g.user_id == user.id:
        raise conflict("OWN_DUTY", "You cannot remove your own access", "អ្នកមិនអាចដកសិទ្ធិខ្លួនឯងបានទេ")
    g.revoked_at, g.revoke_reason, g.version = g.revoked_at or clock.now(), payload.reason, g.version + 1
    await audit(db, request, user, "REVOKE", "Grant", g.id, g.shop_id, reason=payload.reason)
    await db.commit()
    return ok({"id": str(g.id), "revoked": True})


def new_qr_token() -> tuple[str, str, str]:
    raw = vault.token()
    return raw, vault.digest(raw), vault.encrypt(raw)
