"""Scheduled promotions, happy-hour windows, and combo bundle deals."""
import uuid
from decimal import Decimal
from sqlalchemy import Boolean, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, Money, TimestampMixin, UUIDMixin, fk


class ComboBundle(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "combo_bundles"
    __table_args__ = (UniqueConstraint("shop_id", "code", name="uq_bundle_shop_code"),)

    shop_id: Mapped[uuid.UUID] = fk("shops.id", "CASCADE")
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    title_en: Mapped[str] = mapped_column(String(120), nullable=False)
    title_km: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    items_summary: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    bundle_price: Mapped[Decimal] = mapped_column(Money, nullable=False)
    regular_price: Mapped[Decimal] = mapped_column(Money, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KHR", nullable=False)
    days_of_week: Mapped[list[str]] = mapped_column(JSONType, default=lambda: ["mon", "tue", "wed", "thu", "fri", "sat", "sun"], nullable=False)
    start_hour: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    end_hour: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
