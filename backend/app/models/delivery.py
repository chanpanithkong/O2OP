"""M06 delivery pricing & zones, M11 delivery dispatch."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from sqlalchemy import Boolean, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, Money, TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk


class DeliveryZone(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "zones"
    __table_args__ = (UniqueConstraint("outlet_id", "code", "revision", name="uq_zone_outlet_code_rev"),)

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name_en: Mapped[str] = mapped_column(String(80), nullable=False)
    name_km: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    khan: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    sangkat: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    # List of [lat, lng] polygon vertices; validated before publication
    polygon: Mapped[list[list[float]]] = mapped_column(JSONType, default=list, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    strategy: Mapped[str] = mapped_column(String(20), default="ZONE_FLAT", nullable=False)  # ZONE_FLAT | DISTANCE
    fee: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    base_fee: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    per_km_fee: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    max_distance_m: Mapped[int] = mapped_column(Integer, default=10000, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KHR", nullable=False)
    revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DeliveryAddress(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "addresses"

    buyer_ref: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    landmark: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    contact_cipher: Mapped[str] = mapped_column(Text, default="", nullable=False)
    consent_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    address_rev: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class DeliveryDispatch(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "deliveries"
    __table_args__ = (UniqueConstraint("order_id", name="uq_delivery_order"),)

    order_id: Mapped[uuid.UUID] = fk("orders.id", "CASCADE")
    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    address_id: Mapped[Optional[uuid.UUID]] = fk("addresses.id", nullable=True)
    rider_id: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    provider: Mapped[str] = mapped_column(String(20), default="INTERNAL", nullable=False)  # INTERNAL | EXTERNAL
    external_job_key: Mapped[Optional[str]] = mapped_column(String(80), unique=True, nullable=True)
    state: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False, index=True)
    cod_due: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    cod_collected: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KHR", nullable=False)
    proof_ref: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    failed_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assigned_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
