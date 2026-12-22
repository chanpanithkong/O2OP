"""M16 Loyalty Wallets, Points Ledger, Receipt Claims, and Vouchers (API-049..API-051, FR-109..FR-116)."""
from datetime import datetime, timedelta
from decimal import Decimal
import math
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import Buyer, CurrentUser, get_verified_buyer, require_permission
from app.core.exceptions import bad_request, conflict, not_found
from app.models.loyalty import LoyaltyWallet, PointEvent, ReceiptClaim, Voucher, VoucherRedemption
from app.models.merchant import Shop
from app.models.orders import Order
from app.schemas.common import ok
from app.services import clock, vault
from app.services.common import record_audit_log
from app.services.pricing import show
from app.services.tx import lock

router = APIRouter(tags=["Loyalty & Offers"])


def _wallet_out(w: LoyaltyWallet) -> Dict[str, Any]:
    return {
        "id": str(w.id), "shop_id": str(w.shop_id), "buyer_ref": w.buyer_ref,
        "available": w.available, "held": w.held, "debt": w.debt, "consent_at": w.consent_at.isoformat(),
    }


class WalletIn(BaseModel):
    shop_id: uuid.UUID
    consent: bool = True


class EarnIn(BaseModel):
    order_id: uuid.UUID
    eligible_merchandise: Decimal = Field(gt=0)
    rate_divisor: int = Field(default=1000, ge=1)  # Pilot rate: KHR 1,000 = 1 point -> KHR 18,000 = 18 pts


class PointsHoldIn(BaseModel):
    order_id: Optional[uuid.UUID] = None
    points: int = Field(gt=0)
    event_key: str = Field(min_length=2, max_length=120)


class PointsReverseIn(BaseModel):
    order_id: uuid.UUID
    refunded_eligible_amount: Decimal = Field(gt=0)
    rate_divisor: int = Field(default=1000, ge=1)
    event_key: str = Field(min_length=2, max_length=120)


class ReceiptClaimCreateIn(BaseModel):
    shop_id: uuid.UUID
    order_id: uuid.UUID
    eligible_amount: Decimal = Field(gt=0)
    ttl_seconds: int = Field(default=86400, ge=60)


class ReceiptClaimRedeemIn(BaseModel):
    claim_code: str = Field(min_length=4, max_length=64)


class VoucherIn(BaseModel):
    shop_id: uuid.UUID
    code: str = Field(min_length=2, max_length=40)
    title_en: str = Field(min_length=2, max_length=100)
    title_km: str = ""
    discount_type: str = "FIXED"  # FIXED | PERCENT
    discount_value: Decimal = Field(gt=0)
    currency: str = "KHR"
    min_order_amount: Decimal = Decimal(0)
    max_uses: int = Field(default=100, ge=1)
    exclude_delivery: bool = True
    exclusive: bool = True
    eligible_categories: List[str] = Field(default_factory=list)
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None


class VoucherValidateIn(BaseModel):
    shop_id: uuid.UUID
    code: str
    merchandise_subtotal: Decimal = Field(ge=0)
    delivery_fee: Decimal = Field(default=Decimal(0), ge=0)
    other_voucher_codes: List[str] = Field(default_factory=list)


class VoucherReserveIn(BaseModel):
    order_id: uuid.UUID
    discount_amount: Decimal = Field(ge=0)


async def _own_wallet(db: AsyncSession, shop_id: uuid.UUID, buyer: Buyer) -> Optional[LoyaltyWallet]:
    """The buyer's wallet at this shop, also when it was opened from a channel that was linked later (FR-109)."""
    stmt = select(LoyaltyWallet).where(LoyaltyWallet.shop_id == shop_id, LoyaltyWallet.buyer_ref.in_(buyer.refs))
    return (await db.execute(stmt.order_by(LoyaltyWallet.created_at).limit(1).with_for_update())).scalar_one_or_none()


async def _shop_order(db: AsyncSession, order_id: uuid.UUID, shop_id: uuid.UUID) -> Order:
    order = await db.get(Order, order_id)
    if not order or order.shop_id != shop_id:
        raise not_found("Order")
    return order


@router.get("/wallets")
async def list_wallets(shop_id: Optional[uuid.UUID] = None, user: CurrentUser = Depends(require_permission("loyalty", "view")), db: AsyncSession = Depends(get_db)):
    stmt = select(LoyaltyWallet).where(user.shop_filter(LoyaltyWallet.shop_id, "loyalty")).order_by(LoyaltyWallet.created_at.desc())
    if shop_id:
        stmt = stmt.where(LoyaltyWallet.shop_id == shop_id)
    rows = (await db.execute(stmt.limit(100))).scalars().all()
    return ok([_wallet_out(w) for w in rows])


@router.post("/wallets", status_code=201)
async def create_or_get_wallet(body: WalletIn, buyer: Buyer = Depends(get_verified_buyer), db: AsyncSession = Depends(get_db)):
    """API-049 / FR-109: Bind one wallet per merchant shop and verified buyer with explicit consent."""
    if not body.consent:
        raise bad_request("CONSENT_REQUIRED", "Explicit buyer consent is required to bind a loyalty wallet")
    shop = await db.get(Shop, body.shop_id)
    if not shop:
        raise not_found("Shop")
    existing = await _own_wallet(db, body.shop_id, buyer)
    if existing:
        return ok(_wallet_out(existing))
    w = LoyaltyWallet(shop_id=body.shop_id, buyer_ref=buyer.ref, available=0, held=0, debt=0, consent_at=clock.now())
    db.add(w)
    await db.flush()
    await db.commit()
    return ok(_wallet_out(w))


@router.post("/wallets/{wallet_id}/earn")
async def earn_points(wallet_id: uuid.UUID, body: EarnIn, user: CurrentUser = Depends(require_permission("loyalty", "update")), db: AsyncSession = Depends(get_db)):
    """FR-111 / BR-16A: Reward net eligible merchandise floor only after payment & completed handoff."""
    w = await lock(db, LoyaltyWallet, wallet_id, "LoyaltyWallet")
    user.require(w.shop_id, None, "loyalty", "update", "LoyaltyWallet")
    order = await _shop_order(db, body.order_id, w.shop_id)
    if order.pay_state not in ("VERIFIED", "PARTIALLY_REFUNDED") or order.fulfillment not in ("HANDED_OFF", "COMPLETED"):
        raise conflict("ORDER_NOT_ELIGIBLE", "Points are awarded only after verified payment and completed handoff")
    pts = math.floor(float(body.eligible_merchandise) / body.rate_divisor)
    if pts <= 0:
        return ok({"earned": 0, "wallet": _wallet_out(w)})
    ev_key = f"earn:{order.id}"
    exists = (await db.execute(select(PointEvent).where(PointEvent.event_key == ev_key))).scalar_one_or_none()
    if exists:
        if exists.wallet_id != w.id:
            raise conflict("ALREADY_EARNED", "This order already earned points in another wallet")
        return ok({"earned": exists.delta, "wallet": _wallet_out(w), "idempotent": True})
    w.available += pts
    w.version += 1
    db.add(PointEvent(wallet_id=w.id, order_id=order.id, delta=pts, reason="EARN", event_key=ev_key))
    await db.commit()
    return ok({"earned": pts, "wallet": _wallet_out(w)})


@router.post("/wallets/{wallet_id}/hold")
async def hold_points(wallet_id: uuid.UUID, body: PointsHoldIn, buyer: Buyer = Depends(get_verified_buyer), db: AsyncSession = Depends(get_db)):
    """FR-113: Row-locked concurrency-safe point hold preventing double spending. Only the wallet's owner may hold its points."""
    w = await lock(db, LoyaltyWallet, wallet_id, "LoyaltyWallet")
    if w.buyer_ref not in buyer.refs:
        raise not_found("LoyaltyWallet")
    if body.order_id:
        order = await db.get(Order, body.order_id)
        if not order or order.shop_id != w.shop_id or order.buyer_ref not in buyer.refs:
            raise not_found("Order")
    exists = (await db.execute(select(PointEvent).where(PointEvent.event_key == body.event_key))).scalar_one_or_none()
    if exists:
        if exists.wallet_id != w.id:
            raise conflict("KEY_CONFLICT", "This event key was already used")
        return ok({"held": abs(exists.delta), "wallet": _wallet_out(w), "idempotent": True})
    if w.available < body.points:
        raise conflict("INSUFFICIENT_POINTS", f"Requested {body.points} points, only {w.available} available")
    w.available -= body.points
    w.held += body.points
    w.version += 1
    db.add(PointEvent(wallet_id=w.id, order_id=body.order_id, delta=-body.points, reason="HOLD", event_key=body.event_key))
    await db.commit()
    return ok({"held": body.points, "wallet": _wallet_out(w)})


@router.post("/wallets/{wallet_id}/reverse")
async def reverse_points(wallet_id: uuid.UUID, body: PointsReverseIn, user: CurrentUser = Depends(require_permission("loyalty", "update")), db: AsyncSession = Depends(get_db)):
    """FR-112 / BR-16B: Partial refund reverses only affected points."""
    w = await lock(db, LoyaltyWallet, wallet_id, "LoyaltyWallet")
    user.require(w.shop_id, None, "loyalty", "update", "LoyaltyWallet")
    await _shop_order(db, body.order_id, w.shop_id)
    exists = (await db.execute(select(PointEvent).where(PointEvent.event_key == body.event_key))).scalar_one_or_none()
    if exists:
        if exists.wallet_id != w.id:
            raise conflict("KEY_CONFLICT", "This event key was already used")
        return ok({"reversed": abs(exists.delta), "wallet": _wallet_out(w), "idempotent": True})
    rev_pts = math.floor(float(body.refunded_eligible_amount) / body.rate_divisor)
    if rev_pts <= 0:
        return ok({"reversed": 0, "wallet": _wallet_out(w)})
    orig = (await db.execute(select(PointEvent).where(PointEvent.wallet_id == w.id, PointEvent.order_id == body.order_id, PointEvent.reason == "EARN"))).scalar_one_or_none()
    if w.available >= rev_pts:
        w.available -= rev_pts
    else:
        shortfall = rev_pts - w.available
        w.available = 0
        w.debt += shortfall
    w.version += 1
    db.add(PointEvent(wallet_id=w.id, order_id=body.order_id, delta=-rev_pts, reason="REFUND_REVERSAL", event_key=body.event_key, prior_id=orig.id if orig else None))
    await db.commit()
    return ok({"reversed": rev_pts, "wallet": _wallet_out(w)})


@router.post("/receipt-claims", status_code=201)
async def issue_receipt_claim(body: ReceiptClaimCreateIn, user: CurrentUser = Depends(require_permission("loyalty", "create")), db: AsyncSession = Depends(get_db)):
    """FR-110: Issue an expiring guest receipt claim after a paid walk-in sale."""
    user.require(body.shop_id, None, "loyalty", "create", "Shop")
    await _shop_order(db, body.order_id, body.shop_id)
    pts = math.floor(float(body.eligible_amount) / 1000)
    code = f"CLM-{vault.token()[:10].upper()}"
    claim = ReceiptClaim(
        shop_id=body.shop_id, order_id=body.order_id, claim_token_hash=vault.digest(code),
        claim_code=code, eligible_amount=body.eligible_amount, points_value=pts,
        expires_at=clock.now() + timedelta(seconds=body.ttl_seconds),
    )
    db.add(claim)
    await db.flush()
    await db.commit()
    return ok({"id": str(claim.id), "claim_code": code, "points_value": pts, "expires_at": claim.expires_at.isoformat()})


@router.post("/receipt-claims/redeem")
async def redeem_receipt_claim(body: ReceiptClaimRedeemIn, buyer: Buyer = Depends(get_verified_buyer), db: AsyncSession = Depends(get_db)):
    """API-050 / FR-110: Single-owner atomic redemption of a guest walk-in receipt claim."""
    h = vault.digest(body.claim_code.strip().upper())
    claim = (await db.execute(select(ReceiptClaim).where(ReceiptClaim.claim_token_hash == h).with_for_update())).scalar_one_or_none()
    if not claim:
        raise not_found("ReceiptClaim")
    if claim.redeemed_by is not None:
        raise conflict("CLAIM_ALREADY_REDEEMED", "This receipt claim has already been redeemed")
    if claim.expires_at < clock.now():
        raise conflict("CLAIM_EXPIRED", "This receipt claim has expired")

    w = await _own_wallet(db, claim.shop_id, buyer)
    if not w:
        w = LoyaltyWallet(shop_id=claim.shop_id, buyer_ref=buyer.ref, available=0, held=0, debt=0, consent_at=clock.now())
        db.add(w)
        await db.flush()

    claim.redeemed_by = buyer.ref
    claim.redeemed_at = clock.now()
    w.available += claim.points_value
    w.version += 1
    db.add(PointEvent(wallet_id=w.id, order_id=claim.order_id, delta=claim.points_value, reason="EARN", event_key=f"claim:{claim.id}"))
    await db.commit()
    return ok({"redeemed": True, "points_awarded": claim.points_value, "wallet": _wallet_out(w)})


@router.get("/vouchers")
async def list_vouchers(shop_id: Optional[uuid.UUID] = None, user: CurrentUser = Depends(require_permission("loyalty", "view")), db: AsyncSession = Depends(get_db)):
    stmt = select(Voucher).where(user.shop_filter(Voucher.shop_id, "loyalty")).order_by(Voucher.created_at.desc())
    if shop_id:
        stmt = stmt.where(Voucher.shop_id == shop_id)
    rows = (await db.execute(stmt.limit(100))).scalars().all()
    return ok([
        {
            "id": str(v.id), "shop_id": str(v.shop_id), "code": v.code, "title_en": v.title_en, "title_km": v.title_km,
            "discount_type": v.discount_type, "discount_value": show(v.discount_value, v.currency), "currency": v.currency,
            "min_order_amount": show(v.min_order_amount, v.currency), "max_uses": v.max_uses, "used_count": v.used_count,
            "held_count": v.held_count, "remaining_uses": max(0, v.max_uses - v.used_count - v.held_count),
            "exclude_delivery": v.exclude_delivery, "exclusive": v.exclusive, "active": v.active,
            "starts_at": v.starts_at.isoformat(), "ends_at": v.ends_at.isoformat(),
        }
        for v in rows
    ])


@router.post("/vouchers", status_code=201)
async def create_voucher(body: VoucherIn, user: CurrentUser = Depends(require_permission("loyalty", "create")), db: AsyncSession = Depends(get_db)):
    """FR-114: Configure voucher period, quota, eligible lines, minimum and stacking."""
    user.require(body.shop_id, None, "loyalty", "create", "Shop")
    now = clock.now()
    v = Voucher(
        shop_id=body.shop_id, code=body.code.strip().upper(), title_en=body.title_en.strip(), title_km=body.title_km.strip(),
        discount_type=body.discount_type.upper(), discount_value=body.discount_value, currency=body.currency.upper(),
        min_order_amount=body.min_order_amount, max_uses=body.max_uses, exclude_delivery=body.exclude_delivery,
        exclusive=body.exclusive, eligible_categories=body.eligible_categories,
        starts_at=body.starts_at or now, ends_at=body.ends_at or (now + timedelta(days=90)), active=True,
    )
    db.add(v)
    await db.flush()
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="CREATE", entity_type="Voucher", entity_id=str(v.id), shop_id=body.shop_id)
    await db.commit()
    return ok({"id": str(v.id), "code": v.code, "max_uses": v.max_uses, "discount_value": show(v.discount_value, v.currency)})


@router.post("/vouchers/validate")
async def validate_voucher(body: VoucherValidateIn, db: AsyncSession = Depends(get_db)):
    """API-051 / FR-114: Check voucher eligibility without committing."""
    now = clock.now()
    v = (await db.execute(select(Voucher).where(Voucher.shop_id == body.shop_id, Voucher.code == body.code.strip().upper()))).scalar_one_or_none()
    if not v or not v.active:
        return ok({"eligible": False, "reason": "VOUCHER_NOT_FOUND"})
    if now < v.starts_at or now > v.ends_at:
        return ok({"eligible": False, "reason": "VOUCHER_OUTSIDE_PERIOD"})
    if v.used_count + v.held_count >= v.max_uses:
        return ok({"eligible": False, "reason": "VOUCHER_QUOTA_EXHAUSTED"})
    if v.exclusive and body.other_voucher_codes:
        return ok({"eligible": False, "reason": "EXCLUSIVE_NO_STACKING"})
    basis = body.merchandise_subtotal if v.exclude_delivery else (body.merchandise_subtotal + body.delivery_fee)
    if basis < v.min_order_amount:
        return ok({"eligible": False, "reason": "BELOW_MINIMUM_SPEND", "min_order_amount": show(v.min_order_amount, v.currency)})

    if v.discount_type == "PERCENT":
        disc = (basis * v.discount_value / Decimal(100)).quantize(Decimal("0.01"))
    else:
        disc = min(v.discount_value, basis)

    return ok({
        "eligible": True, "voucher_id": str(v.id), "code": v.code, "exclude_delivery": v.exclude_delivery,
        "exclusive": v.exclusive, "discount_amount": show(disc, v.currency), "currency": v.currency,
        "remaining_uses": max(0, v.max_uses - v.used_count - v.held_count),
    })


@router.post("/vouchers/{voucher_id}/reserve")
async def reserve_voucher(voucher_id: uuid.UUID, body: VoucherReserveIn, user: CurrentUser = Depends(require_permission("loyalty", "update")), db: AsyncSession = Depends(get_db)):
    """FR-115: Row-locked last-use voucher reservation, by staff of the voucher's shop. Checkout does not call this yet."""
    v = await lock(db, Voucher, voucher_id, "Voucher")
    user.require(v.shop_id, None, "loyalty", "update", "Voucher")
    order = await _shop_order(db, body.order_id, v.shop_id)
    if v.used_count + v.held_count >= v.max_uses:
        raise conflict("VOUCHER_QUOTA_EXHAUSTED", "No remaining uses for this voucher")
    v.held_count += 1
    v.version += 1
    red = VoucherRedemption(voucher_id=v.id, order_id=order.id, buyer_ref=order.buyer_ref, discount_amount=body.discount_amount, state="HELD")
    db.add(red)
    await db.flush()
    await db.commit()
    return ok({"redemption_id": str(red.id), "state": red.state, "remaining_uses": max(0, v.max_uses - v.used_count - v.held_count)})


@router.post("/vouchers/redemptions/{redemption_id}/release")
async def release_voucher_redemption(redemption_id: uuid.UUID, user: CurrentUser = Depends(require_permission("loyalty", "update")), db: AsyncSession = Depends(get_db)):
    """FR-116: Restore one voucher use exactly once when an unpaid checkout expires or cancels."""
    red = await lock(db, VoucherRedemption, redemption_id, "VoucherRedemption")
    v = await lock(db, Voucher, red.voucher_id, "Voucher")
    user.require(v.shop_id, None, "loyalty", "update", "VoucherRedemption")
    if red.state != "HELD":
        return ok({"redemption_id": str(red.id), "state": red.state, "idempotent": True})
    v.held_count = max(0, v.held_count - 1)
    v.version += 1
    red.state = "RELEASED"
    await db.commit()
    return ok({"redemption_id": str(red.id), "state": red.state, "remaining_uses": max(0, v.max_uses - v.used_count - v.held_count)})


@router.post("/vouchers/redemptions/{redemption_id}/finalize")
async def finalize_voucher_redemption(redemption_id: uuid.UUID, user: CurrentUser = Depends(require_permission("loyalty", "update")), db: AsyncSession = Depends(get_db)):
    """FR-116: Convert held voucher use to finalized consumption."""
    red = await lock(db, VoucherRedemption, redemption_id, "VoucherRedemption")
    v = await lock(db, Voucher, red.voucher_id, "Voucher")
    user.require(v.shop_id, None, "loyalty", "update", "VoucherRedemption")
    if red.state != "HELD":
        return ok({"redemption_id": str(red.id), "state": red.state, "idempotent": True})
    v.held_count = max(0, v.held_count - 1)
    v.used_count += 1
    v.version += 1
    red.state = "FINALIZED"
    await db.commit()
    return ok({"redemption_id": str(red.id), "state": red.state, "used_count": v.used_count})
