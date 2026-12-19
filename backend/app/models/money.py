"""M14 KHQR confirmation, M12 POS and drawers, and the refund / shift-close part of M15."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from sqlalchemy import CheckConstraint, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, Money, TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk

LIVE = text("status IN ('CREATED','PENDING')")
OPEN = text("state = 'OPEN'")


class Intent(Base, UUIDMixin, TimestampMixin):
    """One payment attempt. CREATED PENDING VERIFIED EXPIRED REVIEW."""

    __tablename__ = "intents"
    __table_args__ = (
        UniqueConstraint("merchant_ref", name="uq_intent_ref"),
        Index("uq_intent_live", "order_id", unique=True, postgresql_where=LIVE, sqlite_where=LIVE),
    )

    order_id: Mapped[uuid.UUID] = fk("orders.id")
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    receiver_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    payee_name: Mapped[str] = mapped_column(String(80), nullable=False)
    merchant_ref: Mapped[str] = mapped_column(String(60), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    qr_payload: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)  # payment clock start; never moves
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    grace_until: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)
    inquiries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="CREATED", nullable=False, index=True)


class Callback(Base, UUIDMixin, TimestampMixin):
    """Verified provider notification inbox. Rows are committed before the acknowledgment (FR-093)."""

    __tablename__ = "callbacks"
    __table_args__ = (UniqueConstraint("provider", "account_ref", "event_ref", name="uq_callback_event"),)

    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    account_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    event_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    merchant_ref: Mapped[str] = mapped_column(String(60), nullable=False)
    digest: Mapped[str] = mapped_column(String(64), nullable=False)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    state: Mapped[str] = mapped_column(String(12), default="PENDING", nullable=False, index=True)  # PENDING DONE


class Payment(Base, UUIDMixin, TimestampMixin):
    """Money received. APPLIED to its order, or UNAPPLIED (late / duplicate / mismatched) until finance decides."""

    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("provider_ref", "transfer_ref", name="uq_payment_transfer"),
        CheckConstraint("amount > 0", name="ck_payment_amount"),
    )

    order_id: Mapped[uuid.UUID] = fk("orders.id")
    intent_id: Mapped[Optional[uuid.UUID]] = fk("intents.id", nullable=True)
    method: Mapped[str] = mapped_column(String(10), nullable=False)  # KHQR | CASH
    provider_ref: Mapped[str] = mapped_column(String(110), nullable=False)  # provider:account, or the shift for cash
    transfer_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    verified_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False)


class PaymentCase(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """One case per discrepancy. type: LATE_FUNDS DUPLICATE MISMATCH CALLBACK_CHANGED."""

    __tablename__ = "payment_cases"
    __table_args__ = (UniqueConstraint("type", "source_ref", name="uq_payment_case"),)

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    order_id: Mapped[Optional[uuid.UUID]] = fk("orders.id", nullable=True)
    payment_id: Mapped[Optional[uuid.UUID]] = fk("payments.id", nullable=True)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="OPEN", nullable=False, index=True)
    decision: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_by: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)


class Refund(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """REQUESTED SUBMITTED CONFIRMED, or REJECTED / FAILED (which free the reserved amount)."""

    __tablename__ = "refunds"
    __table_args__ = (CheckConstraint("amount > 0", name="ck_refund_amount"),)

    payment_id: Mapped[uuid.UUID] = fk("payments.id")
    requester_id: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)  # null = opened by the system or the buyer
    approver_id: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    shift_id: Mapped[Optional[uuid.UUID]] = fk("shifts.id", nullable=True)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    payout_ref: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    provider_ref: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    state: Mapped[str] = mapped_column(String(12), default="REQUESTED", nullable=False, index=True)


class Terminal(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "terminals"
    __table_args__ = (UniqueConstraint("outlet_id", "device_ref", name="uq_terminal_device"),)

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    device_ref: Mapped[str] = mapped_column(String(40), nullable=False)
    printer_profile: Mapped[str] = mapped_column(String(40), default="80MM", nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class Shift(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """OPEN -> COUNTED -> CLOSED."""

    __tablename__ = "shifts"
    __table_args__ = (Index("uq_shift_open", "terminal_id", "currency", unique=True, postgresql_where=OPEN, sqlite_where=OPEN),)

    terminal_id: Mapped[uuid.UUID] = fk("terminals.id")
    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    cashier_id: Mapped[uuid.UUID] = fk("users.id")
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    opening: Mapped[Decimal] = mapped_column(Money, nullable=False)
    opened_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    counted: Mapped[Optional[Decimal]] = mapped_column(Money, nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    last_seq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    state: Mapped[str] = mapped_column(String(10), default="OPEN", nullable=False)


class Sale(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "sales"
    __table_args__ = (UniqueConstraint("order_id", name="uq_sale_order"),)

    shift_id: Mapped[uuid.UUID] = fk("shifts.id")
    order_id: Mapped[uuid.UUID] = fk("orders.id")
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    total: Mapped[Decimal] = mapped_column(Money, nullable=False)
    received: Mapped[Optional[Decimal]] = mapped_column(Money, nullable=True)
    change: Mapped[Optional[Decimal]] = mapped_column(Money, nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="COMMITTED", nullable=False)  # COMMITTED PENDING_QR EXPIRED


class CashMove(Base, UUIDMixin, TimestampMixin):
    """Append-only drawer ledger. Positive amount plus direction."""

    __tablename__ = "cash_moves"
    __table_args__ = (
        UniqueConstraint("kind", "source_ref", name="uq_cash_source"),
        UniqueConstraint("shift_id", "seq", name="uq_cash_seq"),
        CheckConstraint("amount > 0", name="ck_cash_amount"),
    )

    shift_id: Mapped[uuid.UUID] = fk("shifts.id")
    order_id: Mapped[Optional[uuid.UUID]] = fk("orders.id", nullable=True)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    direction: Mapped[str] = mapped_column(String(3), nullable=False)  # IN | OUT
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)  # TENDER CHANGE REFUND
    source_ref: Mapped[str] = mapped_column(String(80), nullable=False)


class Closing(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """Frozen shift statement. No cash move can be posted after cutoff_seq."""

    __tablename__ = "closings"
    __table_args__ = (UniqueConstraint("shift_id", name="uq_closing_shift"),)

    shift_id: Mapped[uuid.UUID] = fk("shifts.id")
    cutoff_seq: Mapped[int] = mapped_column(Integer, nullable=False)
    statement: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    expected: Mapped[Decimal] = mapped_column(Money, nullable=False)
    counted: Mapped[Decimal] = mapped_column(Money, nullable=False)
    variance: Mapped[Decimal] = mapped_column(Money, nullable=False)
    counted_by: Mapped[uuid.UUID] = fk("users.id")
    approved_by: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class SandboxTransfer(Base, UUIDMixin, TimestampMixin):
    """Stand-in for the bank's own records while PAYMENT_PROVIDER=sandbox. Not part of the SRS."""

    __tablename__ = "sandbox_transfers"

    merchant_ref: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    transfer_ref: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    account_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="PAID", nullable=False)  # PENDING | PAID
