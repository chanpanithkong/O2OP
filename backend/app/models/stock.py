"""M13 Shared inventory."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import BigInteger, Boolean, CheckConstraint, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import Qty, TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk


class Balance(Base, UUIDMixin, TimestampMixin):
    """ATP = on_hand - held - blocked - buffer (FR-077). `seq` grows by one per committed change."""

    __tablename__ = "balances"
    __table_args__ = (
        UniqueConstraint("outlet_id", "sku_id", name="uq_balance"),
        CheckConstraint("on_hand >= 0 AND held >= 0 AND blocked >= 0 AND buffer >= 0", name="ck_balance_nonnegative"),
    )

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    sku_id: Mapped[uuid.UUID] = fk("skus.id")
    on_hand: Mapped[Decimal] = mapped_column(Qty, default=Decimal(0), nullable=False)
    held: Mapped[Decimal] = mapped_column(Qty, default=Decimal(0), nullable=False)
    blocked: Mapped[Decimal] = mapped_column(Qty, default=Decimal(0), nullable=False)
    buffer: Mapped[Decimal] = mapped_column(Qty, default=Decimal(0), nullable=False)
    low_at: Mapped[Decimal] = mapped_column(Qty, default=Decimal(0), nullable=False)
    seq: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    @property
    def atp(self) -> Decimal:
        return self.on_hand - self.held - self.blocked - self.buffer


class Hold(Base, UUIDMixin, TimestampMixin):
    """Per order line and component. HELD -> ALLOCATED -> CONSUMED, or RELEASED once."""

    __tablename__ = "holds"
    __table_args__ = (
        UniqueConstraint("order_line_id", "balance_id", name="uq_hold"),
        CheckConstraint("qty > 0", name="ck_hold_qty"),
        Index("ix_hold_order_state", "order_id", "state"),
    )

    order_id: Mapped[uuid.UUID] = fk("orders.id", "CASCADE", index=False)
    order_line_id: Mapped[uuid.UUID] = fk("order_lines.id", "CASCADE")
    balance_id: Mapped[uuid.UUID] = fk("balances.id")
    qty: Mapped[Decimal] = mapped_column(Qty, nullable=False)
    state: Mapped[str] = mapped_column(String(10), default="HELD", nullable=False)


class Movement(Base, UUIDMixin, TimestampMixin):
    """Append-only physical stock ledger."""

    __tablename__ = "movements"
    __table_args__ = (UniqueConstraint("balance_id", "source_ref", "reason", name="uq_movement_source"),)

    balance_id: Mapped[uuid.UUID] = fk("balances.id")
    order_id: Mapped[Optional[uuid.UUID]] = fk("orders.id", nullable=True)
    delta: Mapped[Decimal] = mapped_column(Qty, nullable=False)
    on_hand_after: Mapped[Decimal] = mapped_column(Qty, nullable=False)
    reason: Mapped[str] = mapped_column(String(12), nullable=False)  # RECEIPT ISSUE COUNT SHRINKAGE RETURN
    source_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reversed_id: Mapped[Optional[uuid.UUID]] = fk("movements.id", nullable=True)


class StockRequest(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """Count difference or shrinkage waiting for a second person (FR-088)."""

    __tablename__ = "stock_requests"

    balance_id: Mapped[uuid.UUID] = fk("balances.id")
    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    kind: Mapped[str] = mapped_column(String(12), nullable=False)  # COUNT | SHRINKAGE
    quantity: Mapped[Decimal] = mapped_column(Qty, nullable=False)  # counted quantity, or units lost
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(String(10), default="PENDING", nullable=False, index=True)
    requested_by: Mapped[uuid.UUID] = fk("users.id")
    decided_by: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class StockEvent(Base, UUIDMixin, TimestampMixin):
    """Ordered feed. `cursor` is gap-free per outlet, `seq` per balance (FR-084)."""

    __tablename__ = "stock_events"
    __table_args__ = (
        UniqueConstraint("balance_id", "seq", name="uq_stock_event_seq"),
        UniqueConstraint("outlet_id", "cursor", name="uq_stock_event_cursor"),
    )

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    balance_id: Mapped[uuid.UUID] = fk("balances.id")
    sku_id: Mapped[uuid.UUID] = fk("skus.id")
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    cursor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    available: Mapped[Decimal] = mapped_column(Qty, nullable=False)
    visible: Mapped[bool] = mapped_column(Boolean, nullable=False)
