"""M18 finance & audit report runs with scoped permission validation at request and download."""
import uuid
from datetime import datetime
from typing import Any, Optional
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, TimestampMixin, UTCDateTime, UUIDMixin, fk


class ReportRun(Base, UUIDMixin, TimestampMixin):
    """Frozen report export metadata (FR-130, FR-133, BR-18A)."""

    __tablename__ = "report_runs"

    shop_id: Mapped[Optional[uuid.UUID]] = fk("shops.id", nullable=True)
    outlet_id: Mapped[Optional[uuid.UUID]] = fk("outlets.id", nullable=True)
    actor_id: Mapped[uuid.UUID] = fk("users.id")
    report_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    format: Mapped[str] = mapped_column(String(10), default="csv", nullable=False)
    filters: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    cutoff: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    state: Mapped[str] = mapped_column(String(12), default="READY", nullable=False)  # PENDING | READY | FAILED
    artifact_ref: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checksum: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
