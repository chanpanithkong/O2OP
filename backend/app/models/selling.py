"""M05 basket, M06 quote (pickup and table only in the pilot), M07 atomic checkout."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from sqlalchemy import CheckConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONType, Money, Qty, TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk


class Cart(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "carts"

    owner_ref: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    visit_id: Mapped[Optional[uuid.UUID]] = fk("visits.id", nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="ACTIVE", nullable=False)  # ACTIVE | COMMITTED
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    lines: Mapped[list["CartLine"]] = relationship(cascade="all, delete-orphan", order_by="CartLine.created_at")


class CartLine(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "cart_lines"
    __table_args__ = (CheckConstraint("qty > 0", name="ck_cart_qty"),)

    cart_id: Mapped[uuid.UUID] = fk("carts.id", "CASCADE")
    sku_id: Mapped[uuid.UUID] = fk("skus.id")
    qty: Mapped[Decimal] = mapped_column(Qty, nullable=False)
    options: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)  # sorted "group:choice"


class Quote(Base, UUIDMixin, TimestampMixin):
    """Immutable priced snapshot with a fixed lifetime (FR-046)."""

    __tablename__ = "quotes"

    cart_id: Mapped[uuid.UUID] = fk("carts.id", "CASCADE")
    cart_version: Mapped[int] = mapped_column(Integer, nullable=False)
    mode: Mapped[str] = mapped_column(String(10), nullable=False)
    table_id: Mapped[Optional[uuid.UUID]] = fk("dining_tables.id", nullable=True)
    zone_id: Mapped[Optional[uuid.UUID]] = fk("zones.id", nullable=True)
    address_id: Mapped[Optional[uuid.UUID]] = fk("addresses.id", nullable=True)
    address_rev: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    delivery_fee: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    voucher_code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    due: Mapped[Decimal] = mapped_column(Money, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Checkout(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "checkouts"
    __table_args__ = (UniqueConstraint("quote_id", name="uq_checkout_quote"),)  # one order per accepted quote

    quote_id: Mapped[uuid.UUID] = fk("quotes.id")
    order_id: Mapped[uuid.UUID] = fk("orders.id")


class OperationKey(Base, UUIDMixin, TimestampMixin):
    """Idempotency register (FR-048). Committed in the same transaction as the effect it protects."""

    __tablename__ = "operation_keys"
    __table_args__ = (UniqueConstraint("principal_ref", "scope", "key_hash", name="uq_operation_key"),)

    principal_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    scope: Mapped[str] = mapped_column(String(60), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
