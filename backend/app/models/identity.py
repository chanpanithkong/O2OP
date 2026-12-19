"""M01 Identity and access: buyer identities, one-time challenges, buyer sessions, staff duty grants."""
import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk


class Identity(Base, UUIDMixin, TimestampMixin):
    """One verified provider subject. A linked channel points at its primary identity (FR-004)."""

    __tablename__ = "identities"
    __table_args__ = (UniqueConstraint("provider", "subject_hash", name="uq_identity_subject"),)

    subject_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)  # PHONE | TELEGRAM
    phone_cipher: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    language: Mapped[str] = mapped_column(String(5), default="km", nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    primary_id: Mapped[Optional[uuid.UUID]] = fk("identities.id", nullable=True)


class Challenge(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "challenges"
    __table_args__ = (Index("ix_challenge_dest", "destination_hash", "issued_at"),)

    destination_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    destination_cipher: Mapped[str] = mapped_column(Text, nullable=False)
    verifier_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    purpose: Mapped[str] = mapped_column(String(20), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    tries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class BuyerSession(Base, UUIDMixin, TimestampMixin):
    """SRS `sessions`. One row is one refresh family; `refresh_hash` rotates on every refresh."""

    __tablename__ = "sessions"

    identity_id: Mapped[uuid.UUID] = fk("identities.id", "CASCADE")
    device_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    refresh_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    launch_hash: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)  # one exchange per Telegram launch
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class Grant(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """A bounded duty: user x role x shop x (one outlet | all outlets) x period (FR-010)."""

    __tablename__ = "grants"
    __table_args__ = (Index("ix_grant_active", "user_id", "shop_id", "start_at", "end_at"),)

    user_id: Mapped[uuid.UUID] = fk("users.id", "CASCADE")
    shop_id: Mapped[uuid.UUID] = fk("shops.id", "CASCADE")
    outlet_id: Mapped[Optional[uuid.UUID]] = fk("outlets.id", "CASCADE", nullable=True)
    role: Mapped[str] = mapped_column(String(40), nullable=False)
    start_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    end_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    revoke_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
