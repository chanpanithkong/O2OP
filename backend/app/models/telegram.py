"""M17 Telegram staff group bindings, deduplicated bot updates, and message delivery log."""
import uuid
from datetime import datetime
from typing import Any, Optional
from sqlalchemy import BigInteger, Boolean, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, TimestampMixin, UTCDateTime, UUIDMixin, fk


class BotBinding(Base, UUIDMixin, TimestampMixin):
    """Verified private buyer or staff group Telegram destination (FR-117)."""

    __tablename__ = "bot_bindings"

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    outlet_id: Mapped[Optional[uuid.UUID]] = fk("outlets.id", nullable=True)
    identity_ref: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    purpose: Mapped[str] = mapped_column(String(20), nullable=False)  # STAFF_GROUP | BUYER_PRIVATE
    chat_cipher: Mapped[str] = mapped_column(Text, default="", nullable=False)
    challenge_token: Mapped[Optional[str]] = mapped_column(String(80), unique=True, nullable=True)
    challenge_expires_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    disabled_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    bot_blocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class BotUpdate(Base, UUIDMixin, TimestampMixin):
    """Deduplicated Telegram webhook updates (FR-118, BR-17B)."""

    __tablename__ = "bot_updates"
    __table_args__ = (UniqueConstraint("bot_ref", "update_no", name="uq_bot_update"),)

    bot_ref: Mapped[str] = mapped_column(String(40), nullable=False)
    update_no: Mapped[int] = mapped_column(BigInteger, nullable=False)
    digest: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[str] = mapped_column(String(30), default="ACCEPTED", nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)


class TelegramMessage(Base, UUIDMixin, TimestampMixin):
    """Logical message emissions with obsolete-event suppression (FR-121, FR-122, RPT-17)."""

    __tablename__ = "messages"
    __table_args__ = (UniqueConstraint("binding_id", "purpose", "order_id", "event_rev", name="uq_tg_msg_rev"),)

    order_id: Mapped[Optional[uuid.UUID]] = fk("orders.id", nullable=True)
    binding_id: Mapped[uuid.UUID] = fk("bot_bindings.id")
    purpose: Mapped[str] = mapped_column(String(30), nullable=False)
    event_rev: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status_rank: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    state: Mapped[str] = mapped_column(String(16), default="SENT", nullable=False, index=True)  # SENT | SUPPRESSED | FAILED | BLOCKED
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    sent_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
