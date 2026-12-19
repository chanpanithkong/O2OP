"""M16 loyalty wallets, point events, vouchers, redemptions, and guest receipt claims."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from sqlalchemy import Boolean, CheckConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, Money, TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk


class LoyaltyWallet(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """One wallet per merchant shop and verified buyer (FR-109)."""

    __tablename__ = "wallets"
    __table_args__ = (
        UniqueConstraint("shop_id", "buyer_ref", name="uq_wallet_shop_buyer"),
        CheckConstraint("available >= 0 AND held >= 0 AND debt >= 0", name="ck_wallet_balances"),
    )

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    buyer_ref: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    available: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    held: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    debt: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consent_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class PointEvent(Base, UUIDMixin, TimestampMixin):
    """Append-only points ledger (FR-111, FR-112, FR-113)."""

    __tablename__ = "point_events"
    __table_args__ = (UniqueConstraint("event_key", name="uq_point_event_key"),)

    wallet_id: Mapped[uuid.UUID] = fk("wallets.id")
    order_id: Mapped[Optional[uuid.UUID]] = fk("orders.id", nullable=True)
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(30), nullable=False)  # EARN | HOLD | SPEND | RELEASE | REFUND_REVERSAL | EXPIRY
    event_key: Mapped[str] = mapped_column(String(120), nullable=False)
    prior_id: Mapped[Optional[uuid.UUID]] = fk("point_events.id", nullable=True)


class Voucher(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """Shop-scoped promotional voucher with quota, min spend, stacking & delivery exclusion (FR-114)."""

    __tablename__ = "vouchers"
    __table_args__ = (UniqueConstraint("shop_id", "code", name="uq_voucher_shop_code"),)

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title_en: Mapped[str] = mapped_column(String(100), nullable=False)
    title_km: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    discount_type: Mapped[str] = mapped_column(String(10), default="FIXED", nullable=False)  # FIXED | PERCENT
    discount_value: Mapped[Decimal] = mapped_column(Money, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KHR", nullable=False)
    min_order_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    max_uses: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    used_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    held_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    exclude_delivery: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    exclusive: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    eligible_categories: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    ends_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class VoucherRedemption(Base, UUIDMixin, TimestampMixin):
    """Holds and finalizes voucher usage per order (FR-115, FR-116)."""

    __tablename__ = "redemptions"
    __table_args__ = (UniqueConstraint("voucher_id", "order_id", name="uq_redemption_voucher_order"),)

    voucher_id: Mapped[uuid.UUID] = fk("vouchers.id")
    order_id: Mapped[uuid.UUID] = fk("orders.id")
    buyer_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    state: Mapped[str] = mapped_column(String(12), default="HELD", nullable=False, index=True)  # HELD | FINALIZED | RELEASED


class ReceiptClaim(Base, UUIDMixin, TimestampMixin):
    """Expiring single-owner guest receipt claim after paid walk-in sale (FR-110)."""

    __tablename__ = "receipt_claims"
    __table_args__ = (
        UniqueConstraint("order_id", name="uq_receipt_claim_order"),
        UniqueConstraint("claim_token_hash", name="uq_receipt_claim_token"),
    )

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    order_id: Mapped[uuid.UUID] = fk("orders.id")
    claim_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    claim_code: Mapped[str] = mapped_column(String(32), nullable=False)
    eligible_amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    points_value: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    redeemed_by: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    redeemed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
