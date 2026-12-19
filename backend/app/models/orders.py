"""M09 orders, M10 station work, M11 collection."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from sqlalchemy import Boolean, CheckConstraint, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONType, Money, Qty, TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk


class Order(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """Three independent states (FR-054): fulfillment, pay_state, exception_state."""

    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("shop_id", "public_no", name="uq_order_no"),
        Index("ix_order_board", "outlet_id", "fulfillment", "placed_at"),
    )

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    public_no: Mapped[str] = mapped_column(String(40), nullable=False)
    buyer_ref: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(12), nullable=False)  # WEB TELEGRAM POS
    mode: Mapped[str] = mapped_column(String(10), nullable=False)  # PICKUP TABLE COUNTER
    table_id: Mapped[Optional[uuid.UUID]] = fk("dining_tables.id", nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    tender: Mapped[str] = mapped_column(String(10), nullable=False)  # KHQR COUNTER CASH
    gross: Mapped[Decimal] = mapped_column(Money, nullable=False)
    discount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    tax: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    total: Mapped[Decimal] = mapped_column(Money, nullable=False)
    pay_state: Mapped[str] = mapped_column(String(25), nullable=False)
    fulfillment: Mapped[str] = mapped_column(String(15), default="SUBMITTED", nullable=False)
    exception_state: Mapped[str] = mapped_column(String(10), default="NONE", nullable=False)  # NONE | OPEN
    contact_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    contact_cipher: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    note: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    placed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    hold_until: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True, index=True)
    original_promise_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)  # never rewritten (FR-063)
    promise_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    last_seq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    lines: Mapped[list["OrderLine"]] = relationship(order_by="OrderLine.line_no")


class OrderLine(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "order_lines"
    __table_args__ = (CheckConstraint("fulfilled >= 0 AND fulfilled <= ordered", name="ck_line_fulfilled"),)

    order_id: Mapped[uuid.UUID] = fk("orders.id", "CASCADE")
    sku_id: Mapped[uuid.UUID] = fk("skus.id")
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)  # names, code, options, unit price, demand
    ordered: Mapped[Decimal] = mapped_column(Qty, nullable=False)
    fulfilled: Mapped[Decimal] = mapped_column(Qty, default=Decimal(0), nullable=False)
    removed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # buyer-approved shortage
    gross: Mapped[Decimal] = mapped_column(Money, nullable=False)
    discount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    tax: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    net: Mapped[Decimal] = mapped_column(Money, nullable=False)


class OrderEvent(Base, UUIDMixin):
    """Append-only, gap-free per order (FR-070)."""

    __tablename__ = "order_events"
    __table_args__ = (UniqueConstraint("order_id", "seq", name="uq_order_event_seq"),)

    order_id: Mapped[uuid.UUID] = fk("orders.id", "CASCADE")
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    actor_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    previous: Mapped[Optional[str]] = mapped_column(String(25), nullable=True)
    next: Mapped[Optional[str]] = mapped_column(String(25), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Station(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "stations"
    __table_args__ = (UniqueConstraint("outlet_id", "code", name="uq_station_code"),)

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    code: Mapped[str] = mapped_column(String(12), nullable=False)
    name_km: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    name_en: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # KITCHEN BAR PACKING
    routing_rules: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)  # {"categories": [...]}
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Ticket(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """state: QUEUED WORKING COMPLETE CANCELLED (claiming starts the work in one step)."""

    __tablename__ = "tickets"
    __table_args__ = (UniqueConstraint("order_id", "station_id", name="uq_ticket_station"),)

    order_id: Mapped[uuid.UUID] = fk("orders.id", "CASCADE")
    station_id: Mapped[uuid.UUID] = fk("stations.id")
    assigned_to: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    state: Mapped[str] = mapped_column(String(12), default="QUEUED", nullable=False, index=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)

    lines: Mapped[list["TicketLine"]] = relationship(cascade="all, delete-orphan")


class TicketLine(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "ticket_lines"
    __table_args__ = (CheckConstraint("checked_qty >= 0 AND checked_qty <= assigned_qty", name="ck_ticket_checked"),)

    ticket_id: Mapped[uuid.UUID] = fk("tickets.id", "CASCADE")
    order_line_id: Mapped[uuid.UUID] = fk("order_lines.id", "CASCADE")
    assigned_qty: Mapped[Decimal] = mapped_column(Qty, nullable=False)
    checked_qty: Mapped[Decimal] = mapped_column(Qty, default=Decimal(0), nullable=False)


class Pickup(Base, UUIDMixin, TimestampMixin):
    """One row per order that reached READY; released_at is set exactly once."""

    __tablename__ = "pickups"
    __table_args__ = (UniqueConstraint("order_id", name="uq_pickup_order"),)

    order_id: Mapped[uuid.UUID] = fk("orders.id", "CASCADE", index=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    tries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    verified_by: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    released_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class WorkIssue(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """kind: SHORTAGE (needs buyer consent) DISPOSITION (goods already issued) ALLOCATION (count below holds) OTHER."""

    __tablename__ = "work_issues"

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    order_id: Mapped[Optional[uuid.UUID]] = fk("orders.id", "CASCADE", nullable=True)
    ticket_id: Mapped[Optional[uuid.UUID]] = fk("tickets.id", "SET NULL", nullable=True)
    owner_id: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    state: Mapped[str] = mapped_column(String(18), default="OPEN", nullable=False, index=True)  # AWAITING_CONSENT OPEN CLOSED
    remedy: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class TaxLine(Base, UUIDMixin, TimestampMixin):
    """Immutable tax decision per order line (FR-129)."""

    __tablename__ = "tax_lines"

    order_line_id: Mapped[uuid.UUID] = fk("order_lines.id", "CASCADE")
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    rate: Mapped[Decimal] = mapped_column(Qty, nullable=False)
    inclusive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    basis: Mapped[Decimal] = mapped_column(Money, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    event_ref: Mapped[str] = mapped_column(String(80), nullable=False)


class Outbox(Base, UUIDMixin, TimestampMixin):
    """Durable follow-up work, written in the same commit as the business change."""

    __tablename__ = "outbox"
    __table_args__ = (UniqueConstraint("aggregate_ref", "sequence", "topic", "destination", name="uq_outbox_event"),)

    aggregate_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    topic: Mapped[str] = mapped_column(String(40), nullable=False)
    destination: Mapped[str] = mapped_column(String(20), default="telegram", nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    state: Mapped[str] = mapped_column(String(12), default="PENDING", nullable=False, index=True)


class Receipt(Base, UUIDMixin, TimestampMixin):
    """Frozen receipt content. Reprints only count copies (BR-12A)."""

    __tablename__ = "receipts"
    __table_args__ = (UniqueConstraint("order_id", "revision", name="uq_receipt_revision"),)

    order_id: Mapped[uuid.UUID] = fk("orders.id", "CASCADE")
    revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    copies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
