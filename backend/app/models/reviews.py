"""Multi-merchant verified customer ratings and reviews."""
import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, CheckConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin, fk


class ShopReview(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "shop_reviews"
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_review_rating"),
        UniqueConstraint("order_id", name="uq_review_order"),
    )

    shop_id: Mapped[uuid.UUID] = fk("shops.id", "CASCADE")
    order_id: Mapped[Optional[uuid.UUID]] = fk("orders.id", "SET NULL", nullable=True)
    buyer_ref: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    buyer_name: Mapped[str] = mapped_column(String(80), default="Customer", nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    verified_purchase: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reply_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    replied_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
