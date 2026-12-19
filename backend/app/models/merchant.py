"""M02 Merchant activation and M04 printed QR entry."""
import uuid
from datetime import datetime
from typing import Any, Optional
from sqlalchemy import BigInteger, Boolean, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk


class Merchant(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """Tenant root. application_state: DRAFT SUBMITTED APPROVED REJECTED ACTIVE SUSPENDED."""

    __tablename__ = "merchants"

    owner_id: Mapped[uuid.UUID] = fk("users.id")
    legal_name: Mapped[str] = mapped_column(String(200), nullable=False)
    display_name_km: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    display_name_en: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    vertical: Mapped[str] = mapped_column(String(20), default="CAFE", nullable=False)
    tax_id: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    contact_phone: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    application_state: Mapped[str] = mapped_column(String(25), default="DRAFT", nullable=False, index=True)
    reviewer_id: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    decision_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class MerchantDecision(Base, UUIDMixin, TimestampMixin):
    """Append-only screening history (FR-007): earlier decisions survive resubmission."""

    __tablename__ = "merchant_decisions"

    merchant_id: Mapped[uuid.UUID] = fk("merchants.id", "CASCADE")
    reviewed_version: Mapped[int] = mapped_column(Integer, nullable=False)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    reviewer_id: Mapped[uuid.UUID] = fk("users.id")
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)


class Shop(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "shops"

    merchant_id: Mapped[uuid.UUID] = fk("merchants.id")
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    telegram_ref: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name_km: Mapped[str] = mapped_column(String(150), nullable=False)
    name_en: Mapped[str] = mapped_column(String(150), nullable=False)
    theme: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    publication: Mapped[str] = mapped_column(String(15), default="DRAFT", nullable=False)  # DRAFT | PUBLISHED


class Outlet(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "outlets"
    __table_args__ = (UniqueConstraint("shop_id", "code", name="uq_outlet_code"),)

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    code: Mapped[str] = mapped_column(String(12), nullable=False)
    name_km: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    name_en: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    province: Mapped[str] = mapped_column(String(80), nullable=False)
    khan: Mapped[str] = mapped_column(String(80), nullable=False)
    sangkat: Mapped[str] = mapped_column(String(80), nullable=False)
    address: Mapped[str] = mapped_column(Text, default="", nullable=False)
    phone: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    hours: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)  # {"mon": ["07:00","21:00"], ...}
    cutoff_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # stop orders N minutes before close
    timezone: Mapped[str] = mapped_column(String(40), default="Asia/Phnom_Penh", nullable=False)
    modes: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)  # TABLE PICKUP DELIVERY
    currency: Mapped[str] = mapped_column(String(3), default="KHR", nullable=False)
    counter_tender: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pause_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    stock_cursor: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class ReceiverProfile(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """Settlement destination. Needs a second person to activate (FR-016). KHQR is off without one (FR-014)."""

    __tablename__ = "receiver_profiles"
    __table_args__ = (
        Index("uq_receiver_active", "outlet_id", unique=True, postgresql_where=text("state = 'ACTIVE'"), sqlite_where=text("state = 'ACTIVE'")),
    )

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    provider: Mapped[str] = mapped_column(String(20), default="sandbox", nullable=False)
    account_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    payee_name: Mapped[str] = mapped_column(String(80), nullable=False)
    currencies: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    state: Mapped[str] = mapped_column(String(15), default="PENDING", nullable=False)  # PENDING ACTIVE RETIRED REJECTED
    requested_by: Mapped[uuid.UUID] = fk("users.id")
    approved_by: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)


class CatalogImport(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """One upload operation. pages: [{page, blob_key, checksum}], candidates: editable rows."""

    __tablename__ = "catalog_imports"
    __table_args__ = (UniqueConstraint("outlet_id", "operation_key", name="uq_import_operation"),)

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    operation_key: Mapped[str] = mapped_column(String(80), nullable=False)
    pages: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    candidates: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    result: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    reviewer_id: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    status: Mapped[str] = mapped_column(String(15), default="REVIEW", nullable=False)  # REVIEW | APPROVED


class DiningTable(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "dining_tables"
    __table_args__ = (UniqueConstraint("outlet_id", "label", name="uq_table_label"),)

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    label: Mapped[str] = mapped_column(String(20), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class QrLink(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "qr_links"

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    table_id: Mapped[Optional[uuid.UUID]] = fk("dining_tables.id", nullable=True)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # SHOP | TABLE
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    token_cipher: Mapped[str] = mapped_column(Text, nullable=False)  # lets the owner reprint without rotating
    revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    revoke_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Visit(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "visits"

    qr_id: Mapped[Optional[uuid.UUID]] = fk("qr_links.id", nullable=True)
    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    table_id: Mapped[Optional[uuid.UUID]] = fk("dining_tables.id", nullable=True)
    channel: Mapped[str] = mapped_column(String(15), default="WEB", nullable=False)  # WEB | TELEGRAM
    owner_ref: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
