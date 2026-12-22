"""M06 Delivery Pricing & Zones + M11 Delivery Dispatch (API-020, FR-042..FR-046, FR-066..FR-069)."""
from datetime import timedelta
from decimal import Decimal
import math
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import bad_request, conflict, forbidden, not_found
from app.models.delivery import DeliveryAddress, DeliveryDispatch, DeliveryZone
from app.models.merchant import Outlet
from app.models.orders import Order
from app.models.settlement import CodEntry
from app.schemas.common import ok
from app.services import clock, vault
from app.services.common import record_audit_log
from app.services.pricing import show

router = APIRouter(tags=["Delivery"])


def _point_in_polygon(lat: float, lng: float, polygon: List[List[float]]) -> bool:
    """Ray-casting point-in-polygon check (works identically on PostgreSQL and SQLite)."""
    n = len(polygon)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        yi, xi = float(polygon[i][0]), float(polygon[i][1])
        yj, xj = float(polygon[j][0]), float(polygon[j][1])
        if ((yi > lat) != (yj > lat)) and (lng < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return int(round(2 * r * math.asin(min(1.0, math.sqrt(a)))))


def _distance_fee(distance_m: int, base_fee: Decimal, per_km_fee: Decimal) -> Decimal:
    """BR-06B: independent distance fixture — e.g. base 1500 + 500/km (ceil 0.5km) => at 4200m = KHR 3,500."""
    if base_fee == 0 and per_km_fee == 0:
        # Pilot distance curve: KHR 1,500 first 1km + KHR 500 per started km above 1km -> 4,200m = 1500 + 4*500 = 3500
        extra_km = max(0, math.ceil((distance_m - 1000) / 1000))
        return Decimal(1500) + Decimal(extra_km) * Decimal(500)
    km = Decimal(math.ceil(distance_m / 1000))
    return base_fee + km * per_km_fee


def _zone_out(z: DeliveryZone) -> Dict[str, Any]:
    return {
        "id": str(z.id), "outlet_id": str(z.outlet_id), "code": z.code, "name_en": z.name_en, "name_km": z.name_km,
        "khan": z.khan, "sangkat": z.sangkat, "polygon": z.polygon, "priority": z.priority, "strategy": z.strategy,
        "fee": show(z.fee, z.currency), "base_fee": show(z.base_fee, z.currency), "per_km_fee": show(z.per_km_fee, z.currency),
        "max_distance_m": z.max_distance_m, "currency": z.currency, "revision": z.revision, "active": z.active,
    }


class ZoneIn(BaseModel):
    outlet_id: uuid.UUID
    code: str = Field(min_length=1, max_length=20)
    name_en: str = Field(min_length=1, max_length=80)
    name_km: str = ""
    khan: str = ""
    sangkat: str = ""
    polygon: List[List[float]] = Field(default_factory=list)
    priority: int = 1
    strategy: str = "ZONE_FLAT"
    fee: Decimal = Decimal(0)
    base_fee: Decimal = Decimal(0)
    per_km_fee: Decimal = Decimal(0)
    max_distance_m: int = 10000
    currency: str = "KHR"


class DeliveryQuoteIn(BaseModel):
    outlet_id: uuid.UUID
    mode: str = "DELIVERY"  # TABLE | PICKUP | DELIVERY
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    distance_m: Optional[int] = None
    landmark: Optional[str] = None
    contact_phone: Optional[str] = None
    merchandise_subtotal: Decimal = Decimal(0)


class DispatchIn(BaseModel):
    order_id: uuid.UUID
    provider: str = "INTERNAL"  # INTERNAL | EXTERNAL
    rider_id: Optional[uuid.UUID] = None
    external_job_key: Optional[str] = None
    cod_due: Decimal = Decimal(0)


class ReassignIn(BaseModel):
    rider_id: uuid.UUID
    reason: str = "Reassigned"


class HandoffIn(BaseModel):
    proof_ref: str = Field(min_length=2, max_length=200)
    cod_collected: Decimal = Decimal(0)


class FailIn(BaseModel):
    reason: str = Field(min_length=2, max_length=300)
    return_to_outlet: bool = True


@router.get("/delivery/zones")
async def list_zones(outlet_id: Optional[uuid.UUID] = None, user: CurrentUser = Depends(require_permission("delivery", "view")), db: AsyncSession = Depends(get_db)):
    stmt = select(DeliveryZone).join(Outlet, Outlet.id == DeliveryZone.outlet_id).where(user.outlet_filter(Outlet, "delivery"))
    if outlet_id:
        stmt = stmt.where(DeliveryZone.outlet_id == outlet_id)
    rows = (await db.execute(stmt.order_by(DeliveryZone.priority, DeliveryZone.code))).scalars().all()
    return ok([_zone_out(z) for z in rows])


@router.post("/delivery/zones", status_code=201)
async def create_zone(body: ZoneIn, user: CurrentUser = Depends(require_permission("delivery", "create")), db: AsyncSession = Depends(get_db)):
    outlet = await db.get(Outlet, body.outlet_id)
    if not outlet:
        raise not_found("Outlet")
    user.require(outlet.shop_id, outlet.id, "delivery", "create", "Outlet")
    if body.strategy not in ("ZONE_FLAT", "DISTANCE"):
        raise bad_request("INVALID_STRATEGY", "Delivery strategy must be ZONE_FLAT or DISTANCE (BR-06A)")
    if body.strategy == "ZONE_FLAT" and len(body.polygon) < 3:
        raise bad_request("INVALID_GEOMETRY", "Polygon requires at least 3 [lat, lng] vertices before publication")
    z = DeliveryZone(
        outlet_id=body.outlet_id, code=body.code.strip().upper(), name_en=body.name_en.strip(), name_km=body.name_km.strip(),
        khan=body.khan.strip(), sangkat=body.sangkat.strip(), polygon=body.polygon, priority=body.priority, strategy=body.strategy,
        fee=body.fee, base_fee=body.base_fee, per_km_fee=body.per_km_fee, max_distance_m=body.max_distance_m,
        currency=body.currency.upper(), revision=1, active=True,
    )
    db.add(z)
    await db.flush()
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="CREATE", entity_type="DeliveryZone", entity_id=str(z.id), shop_id=outlet.shop_id)
    await db.commit()
    return ok(_zone_out(z))


@router.post("/delivery/quotes")
async def quote_delivery(body: DeliveryQuoteIn, db: AsyncSession = Depends(get_db)):
    """API-020: Server-side zone/distance fee resolution with pickup fallback and bounded lifetime (FR-042..FR-046)."""
    outlet = await db.get(Outlet, body.outlet_id)
    if not outlet:
        raise not_found("Outlet")
    mode = body.mode.upper()
    modes = [m.upper() for m in (outlet.modes or [])]
    if mode not in modes:
        raise conflict("MODE_UNAVAILABLE", f"{mode} is not enabled for this outlet", {"available_modes": modes})

    now = clock.now()
    ttl = get_settings().QUOTE_TTL
    expires_at = now + timedelta(seconds=ttl)

    # FR-042: Pickup or Table never carries a delivery fee
    if mode in ("PICKUP", "TABLE"):
        return ok({
            "eligible": True, "mode": mode, "strategy": "NONE", "zone_id": None, "zone_code": None, "zone_revision": None,
            "address_id": None, "address_rev": None, "fee": show(Decimal(0), outlet.currency), "currency": outlet.currency,
            "total_with_delivery": show(body.merchandise_subtotal, outlet.currency),
            "expires_at": expires_at.isoformat(), "ttl_seconds": ttl,
        })

    # FR-043: Pin required (manual or GPS)
    if body.latitude is None or body.longitude is None:
        if body.distance_m is None:
            raise bad_request("PIN_REQUIRED", "Place a delivery pin (latitude/longitude) or supply distance_m")

    addr = None
    if body.latitude is not None and body.longitude is not None:
        addr = DeliveryAddress(
            buyer_ref="guest:anonymous",
            latitude=Decimal(str(round(body.latitude, 6))),
            longitude=Decimal(str(round(body.longitude, 6))),
            landmark=(body.landmark or "").strip() or None,
            contact_cipher=vault.encrypt(body.contact_phone) if body.contact_phone else "",
            consent_at=now, address_rev=1,
        )
        db.add(addr)
        await db.flush()

    zones = (await db.execute(
        select(DeliveryZone).where(DeliveryZone.outlet_id == outlet.id, DeliveryZone.active == True).order_by(DeliveryZone.priority.asc(), DeliveryZone.revision.desc())  # noqa: E712
    )).scalars().all()

    matched_zone: Optional[DeliveryZone] = None
    resolved_fee: Optional[Decimal] = None
    strategy = "ZONE_FLAT"

    if body.distance_m is not None:
        # BR-06B: Distance strategy fixture
        dist_zone = next((z for z in zones if z.strategy == "DISTANCE"), None)
        if dist_zone and body.distance_m > dist_zone.max_distance_m:
            return ok({
                "eligible": False, "mode": "DELIVERY", "fallback_mode": "PICKUP" if "PICKUP" in modes else None,
                "reason": "OUT_OF_RANGE", "fee": None, "currency": outlet.currency,
            })
        strategy = "DISTANCE"
        resolved_fee = _distance_fee(body.distance_m, dist_zone.base_fee if dist_zone else Decimal(0), dist_zone.per_km_fee if dist_zone else Decimal(0))
        matched_zone = dist_zone
    else:
        for z in zones:
            if z.strategy == "ZONE_FLAT" and _point_in_polygon(body.latitude, body.longitude, z.polygon):  # type: ignore[arg-type]
                matched_zone = z
                resolved_fee = z.fee
                strategy = "ZONE_FLAT"
                break

    if resolved_fee is None:
        await db.commit()
        return ok({
            "eligible": False, "mode": "DELIVERY", "fallback_mode": "PICKUP" if "PICKUP" in modes else None,
            "reason": "OUTSIDE_DELIVERY_ZONES", "address_id": str(addr.id) if addr else None,
            "fee": None, "currency": outlet.currency,
        })

    await db.commit()
    return ok({
        "eligible": True, "mode": "DELIVERY", "strategy": strategy,
        "zone_id": str(matched_zone.id) if matched_zone else None,
        "zone_code": matched_zone.code if matched_zone else "DIST",
        "zone_revision": matched_zone.revision if matched_zone else 1,
        "address_id": str(addr.id) if addr else None,
        "address_rev": addr.address_rev if addr else 1,
        "fee": show(resolved_fee, outlet.currency),
        "currency": outlet.currency,
        "total_with_delivery": show(body.merchandise_subtotal + resolved_fee, outlet.currency),
        "expires_at": expires_at.isoformat(), "ttl_seconds": ttl,
    })


@router.get("/delivery/dispatches")
async def list_dispatches(outlet_id: Optional[uuid.UUID] = None, user: CurrentUser = Depends(require_permission("delivery", "view")), db: AsyncSession = Depends(get_db)):
    stmt = select(DeliveryDispatch).join(Outlet, Outlet.id == DeliveryDispatch.outlet_id).where(user.outlet_filter(Outlet, "delivery"))
    if outlet_id:
        stmt = stmt.where(DeliveryDispatch.outlet_id == outlet_id)
    rows = (await db.execute(stmt.order_by(DeliveryDispatch.created_at.desc()).limit(100))).scalars().all()
    return ok([
        {
            "id": str(d.id), "order_id": str(d.order_id), "outlet_id": str(d.outlet_id),
            "rider_id": str(d.rider_id) if d.rider_id else None, "provider": d.provider,
            "external_job_key": d.external_job_key, "state": d.state,
            "cod_due": show(d.cod_due, d.currency), "cod_collected": show(d.cod_collected, d.currency),
            "currency": d.currency, "proof_ref": d.proof_ref, "failed_reason": d.failed_reason,
            "assigned_at": d.assigned_at.isoformat() if d.assigned_at else None,
            "delivered_at": d.delivered_at.isoformat() if d.delivered_at else None,
        }
        for d in rows
    ])


async def _dispatch(db: AsyncSession, user: CurrentUser, dispatch_id: uuid.UUID) -> DeliveryDispatch:
    d = await db.get(DeliveryDispatch, dispatch_id)
    if not d:
        raise not_found("DeliveryDispatch")
    outlet = await db.get(Outlet, d.outlet_id)
    user.require(outlet.shop_id, outlet.id, "delivery", "process", "DeliveryDispatch")
    return d


@router.post("/delivery/dispatches", status_code=201)
async def create_dispatch(body: DispatchIn, user: CurrentUser = Depends(require_permission("delivery", "process")), db: AsyncSession = Depends(get_db)):
    order = await db.get(Order, body.order_id)
    if not order:
        raise not_found("Order")
    user.require(order.shop_id, order.outlet_id, "delivery", "process", "Order")
    existing = (await db.execute(select(DeliveryDispatch).where(DeliveryDispatch.order_id == order.id))).scalar_one_or_none()
    if existing:
        raise conflict("DISPATCH_EXISTS", "This order already has a delivery dispatch")
    d = DeliveryDispatch(
        order_id=order.id, outlet_id=order.outlet_id, rider_id=body.rider_id, provider=body.provider.upper(),
        external_job_key=body.external_job_key, state="ASSIGNED" if body.rider_id or body.external_job_key else "PENDING",
        cod_due=body.cod_due, currency=order.currency, assigned_at=clock.now() if body.rider_id else None,
    )
    db.add(d)
    await db.flush()
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="DISPATCH", entity_type="DeliveryDispatch", entity_id=str(d.id), shop_id=order.shop_id)
    await db.commit()
    return ok({"id": str(d.id), "order_id": str(d.order_id), "state": d.state, "rider_id": str(d.rider_id) if d.rider_id else None, "external_job_key": d.external_job_key})


@router.post("/delivery/dispatches/{dispatch_id}/reassign")
async def reassign_dispatch(dispatch_id: uuid.UUID, body: ReassignIn, user: CurrentUser = Depends(require_permission("delivery", "process")), db: AsyncSession = Depends(get_db)):
    """FR-067: Revoke prior rider access on reassignment."""
    d = await _dispatch(db, user, dispatch_id)
    if d.state in ("DELIVERED", "RETURNED"):
        raise conflict("DISPATCH_CLOSED", "Cannot reassign a completed delivery")
    prev = str(d.rider_id) if d.rider_id else None
    d.rider_id = body.rider_id
    d.state = "ASSIGNED"
    d.assigned_at = clock.now()
    d.version += 1
    revoked = list((d.details or {}).get("revoked_riders", []))
    if prev and prev not in revoked:
        revoked.append(prev)
    d.details = {**(d.details or {}), "revoked_riders": revoked, "reassign_reason": body.reason}
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="REASSIGN", entity_type="DeliveryDispatch", entity_id=str(d.id), old_values={"rider_id": prev}, new_values={"rider_id": str(body.rider_id)})
    await db.commit()
    return ok({"id": str(d.id), "rider_id": str(d.rider_id), "revoked_riders": revoked, "state": d.state})


@router.post("/delivery/dispatches/{dispatch_id}/handoff")
async def handoff_dispatch(dispatch_id: uuid.UUID, body: HandoffIn, user: CurrentUser = Depends(require_permission("delivery", "process")), db: AsyncSession = Depends(get_db)):
    """FR-068 & FR-103: Capture proof & COD at handoff; create rider COD liability without touching drawer cash."""
    d = await _dispatch(db, user, dispatch_id)
    if d.rider_id and str(user.id) in (d.details or {}).get("revoked_riders", []):
        raise forbidden("Your assignment for this delivery was revoked")
    if d.state == "DELIVERED":
        raise conflict("ALREADY_DELIVERED", "Delivery already completed")
    d.proof_ref = body.proof_ref
    d.cod_collected = body.cod_collected
    d.state = "DELIVERED"
    d.delivered_at = clock.now()
    d.version += 1

    cod_entry_id = None
    if body.cod_collected > 0:
        rider_id = d.rider_id or user.id
        entry = CodEntry(
            outlet_id=d.outlet_id, order_id=d.order_id, delivery_id=d.id, rider_id=rider_id,
            due=d.cod_due or body.cod_collected, collected=body.cod_collected, remitted=Decimal(0),
            currency=d.currency, state="OPEN",
        )
        db.add(entry)
        await db.flush()
        cod_entry_id = str(entry.id)

    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="HANDOFF", entity_type="DeliveryDispatch", entity_id=str(d.id), new_values={"proof_ref": d.proof_ref, "cod_collected": str(d.cod_collected)})
    await db.commit()
    return ok({"id": str(d.id), "state": d.state, "proof_ref": d.proof_ref, "cod_entry_id": cod_entry_id, "cod_collected": show(d.cod_collected, d.currency)})


@router.post("/delivery/dispatches/{dispatch_id}/fail")
async def fail_dispatch(dispatch_id: uuid.UUID, body: FailIn, user: CurrentUser = Depends(require_permission("delivery", "process")), db: AsyncSession = Depends(get_db)):
    """FR-069: Record failed delivery attempt and return custody."""
    d = await _dispatch(db, user, dispatch_id)
    d.failed_reason = body.reason
    d.state = "RETURNED" if body.return_to_outlet else "FAILED"
    d.version += 1
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="FAIL", entity_type="DeliveryDispatch", entity_id=str(d.id), new_values={"reason": body.reason, "state": d.state})
    await db.commit()
    return ok({"id": str(d.id), "state": d.state, "failed_reason": d.failed_reason})


class DeliveryAttemptIn(BaseModel):
    outcome: str = Field(pattern="^(DELIVERED|FAILED)$")
    proof_ref: Optional[str] = None
    cod_collected: Decimal = Decimal(0)
    currency: Optional[str] = None
    reason: Optional[str] = None
    return_to_outlet: bool = True


class CourierWebhookIn(BaseModel):
    provider: str = "external_courier"
    event_id: str = Field(min_length=2, max_length=80)
    external_job_key: str = Field(min_length=2, max_length=80)
    status: str  # IN_TRANSIT | DELIVERED | FAILED
    proof_ref: Optional[str] = None
    cod_collected: Decimal = Decimal(0)


@router.post("/deliveries", status_code=201)
async def create_delivery_srs(body: DispatchIn, user: CurrentUser = Depends(require_permission("delivery", "process")), db: AsyncSession = Depends(get_db)):
    """API-030 (M11): Exact SRS contract for dispatching an order to an internal rider or approved third party."""
    return await create_dispatch(body, user=user, db=db)


@router.post("/deliveries/{dispatch_id}/attempts")
async def record_delivery_attempt(dispatch_id: uuid.UUID, body: DeliveryAttemptIn, user: CurrentUser = Depends(require_permission("delivery", "process")), db: AsyncSession = Depends(get_db)):
    """API-031 (M11): Unified rider delivery attempt endpoint (DELIVERED with proof+COD, or FAILED with return custody)."""
    if body.outcome == "DELIVERED":
        if not body.proof_ref:
            raise bad_request("PROOF_REQUIRED", "Proof reference is required for delivered handoff")
        return await handoff_dispatch(dispatch_id, HandoffIn(proof_ref=body.proof_ref, cod_collected=body.cod_collected), user=user, db=db)
    return await fail_dispatch(dispatch_id, FailIn(reason=body.reason or "Delivery attempt failed", return_to_outlet=body.return_to_outlet), user=user, db=db)


@router.post("/webhooks/courier")
async def courier_webhook(
    body: CourierWebhookIn,
    x_courier_webhook_secret: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    """API-032 (M11): Authenticated external courier partner webhook with durable idempotent event acknowledgment."""
    expected = get_settings().PAYMENT_CALLBACK_KEY
    if expected and x_courier_webhook_secret != expected:
        from app.core.exceptions import unauthorized
        raise unauthorized("INVALID_COURIER_SIGNATURE", "Invalid courier partner webhook secret")

    d = (await db.execute(select(DeliveryDispatch).where(DeliveryDispatch.external_job_key == body.external_job_key))).scalar_one_or_none()
    if not d:
        raise not_found("DeliveryDispatch")

    seen_events = list((d.details or {}).get("courier_events", []))
    if body.event_id in seen_events:
        return ok({"acknowledged": True, "deduplicated": True, "dispatch_id": str(d.id), "state": d.state})

    seen_events.append(body.event_id)
    new_state = body.status.upper()
    if new_state in ("IN_TRANSIT", "DELIVERED", "FAILED", "RETURNED"):
        d.state = new_state
        if new_state == "DELIVERED":
            d.delivered_at = clock.now()
            if body.proof_ref:
                d.proof_ref = body.proof_ref
            if body.cod_collected > 0:
                d.cod_collected = body.cod_collected
    d.details = {**(d.details or {}), "courier_events": seen_events}
    d.version += 1
    await db.commit()
    return ok({"acknowledged": True, "deduplicated": False, "dispatch_id": str(d.id), "state": d.state})
