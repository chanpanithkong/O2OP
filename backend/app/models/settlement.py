"""M15 COD tracking, rider remittances, provider settlement reconciliation, and double-entry journal lines."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from sqlalchemy import CheckConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, Money, TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk


class CodEntry(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """Independent rider COD liability per order (FR-103); does not increase drawer cash until remitted."""

    __tablename__ = "cod_entries"
    __table_args__ = (
        UniqueConstraint("order_id", name="uq_cod_order"),
        CheckConstraint("collected >= 0 AND remitted >= 0", name="ck_cod_amounts"),
    )

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    order_id: Mapped[uuid.UUID] = fk("orders.id")
    delivery_id: Mapped[Optional[uuid.UUID]] = fk("deliveries.id", nullable=True)
    rider_id: Mapped[uuid.UUID] = fk("users.id")
    due: Mapped[Decimal] = mapped_column(Money, nullable=False)
    collected: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    remitted: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KHR", nullable=False)
    state: Mapped[str] = mapped_column(String(12), default="OPEN", nullable=False, index=True)  # OPEN | PARTIAL | SETTLED


class CodRemittance(Base, UUIDMixin, TimestampMixin):
    """Counted rider cash handoff against a named shift (FR-104, BR-15A, BR-15B)."""

    __tablename__ = "cod_remittances"

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    shift_id: Mapped[uuid.UUID] = fk("shifts.id")
    rider_id: Mapped[uuid.UUID] = fk("users.id")
    cashier_id: Mapped[uuid.UUID] = fk("users.id")
    expected_amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    counted_amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    shortage: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KHR", nullable=False)
    entry_ids: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    remitted_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class SettlementBatch(Base, UUIDMixin, TimestampMixin):
    """Provider gross payments, refunds, fees and bank deposits reconciliation (FR-107, RPT-15)."""

    __tablename__ = "settlements"
    __table_args__ = (UniqueConstraint("shop_id", "provider", "batch_ref", "currency", name="uq_settlement_batch"),)

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    outlet_id: Mapped[Optional[uuid.UUID]] = fk("outlets.id", nullable=True)
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    batch_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KHR", nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    refunds_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    fees_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    expected_credit: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    bank_credit: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    variance: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    matched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    imported_by: Mapped[uuid.UUID] = fk("users.id")
    imported_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class JournalLine(Base, UUIDMixin, TimestampMixin):
    """Append-only double-entry journal lines; post-close corrections link via prior_line_id (FR-136)."""

    __tablename__ = "journal_lines"
    __table_args__ = (CheckConstraint("debit >= 0 AND credit >= 0", name="ck_journal_nonneg"),)

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    outlet_id: Mapped[Optional[uuid.UUID]] = fk("outlets.id", nullable=True)
    entry_no: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entry_date: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)
    account_code: Mapped[str] = mapped_column(String(20), nullable=False)
    account_name: Mapped[str] = mapped_column(String(100), nullable=False)
    debit: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    credit: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KHR", nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    prior_line_id: Mapped[Optional[uuid.UUID]] = fk("journal_lines.id", nullable=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
