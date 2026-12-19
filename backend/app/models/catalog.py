"""M03 Catalog and assortment."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from sqlalchemy import Boolean, CheckConstraint, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONType, Money, Qty, TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk


class Product(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "products"

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    title_km: Mapped[str] = mapped_column(String(200), nullable=False)
    title_en: Mapped[str] = mapped_column(String(200), nullable=False)
    description_km: Mapped[str] = mapped_column(Text, default="", nullable=False)
    description_en: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    synonyms: Mapped[str] = mapped_column(Text, default="", nullable=False)  # one per line; searched as text
    image_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    visibility: Mapped[str] = mapped_column(String(10), default="VISIBLE", nullable=False)  # DRAFT VISIBLE HIDDEN RETIRED
    available_from: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)  # daily schedule, local "HH:MM" (FR-030)
    available_to: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    pharmacy_review: Mapped[str] = mapped_column(String(10), default="NONE", nullable=False)  # NONE PENDING APPROVED REFUSED

    skus: Mapped[list["Sku"]] = relationship(back_populates="product", order_by="Sku.code")
    modifiers: Mapped[list["Modifier"]] = relationship(cascade="all, delete-orphan", order_by="Modifier.group_code")


class Sku(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """tracking: STOCK (own balance) | RECIPE (components only) | NONE (unlimited service item)."""

    __tablename__ = "skus"
    __table_args__ = (
        UniqueConstraint("shop_id", "code", name="uq_sku_code"),
        Index(
            "uq_sku_barcode", "shop_id", "barcode", unique=True,
            postgresql_where=text("active AND barcode IS NOT NULL"), sqlite_where=text("active AND barcode IS NOT NULL"),
        ),
    )

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    product_id: Mapped[uuid.UUID] = fk("products.id")
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    barcode: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    attributes: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)  # {"size": "M", "colour": "Black"}
    unit: Mapped[str] = mapped_column(String(12), default="EA", nullable=False)
    tracking: Mapped[str] = mapped_column(String(10), default="STOCK", nullable=False)
    sellable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)  # false = ingredient only
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    product: Mapped["Product"] = relationship(back_populates="skus")


class Modifier(Base, UUIDMixin, TimestampMixin):
    """choices: [{code, name_km, name_en, price: {"KHR": "0"}, active}]"""

    __tablename__ = "modifiers"
    __table_args__ = (
        UniqueConstraint("product_id", "group_code", name="uq_modifier_group"),
        CheckConstraint("min_count >= 0 AND max_count >= min_count", name="ck_modifier_counts"),
    )

    product_id: Mapped[uuid.UUID] = fk("products.id", "CASCADE")
    group_code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_km: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    name_en: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    choices: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    min_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class Component(Base, UUIDMixin, TimestampMixin):
    """Versioned recipe/pack row. The highest revision of a SKU is current (FR-021)."""

    __tablename__ = "components"
    __table_args__ = (CheckConstraint("factor > 0", name="ck_component_factor"),)

    sku_id: Mapped[uuid.UUID] = fk("skus.id", "CASCADE")
    component_sku_id: Mapped[uuid.UUID] = fk("skus.id")
    option_ref: Mapped[Optional[str]] = mapped_column(String(65), nullable=True)  # "group:choice", or null = always
    factor: Mapped[Decimal] = mapped_column(Qty, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)


class Price(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """SRS effective_range is stored as starts_at / ends_at (half-open) so it also works on SQLite."""

    __tablename__ = "prices"
    __table_args__ = (
        Index("ix_price_lookup", "outlet_id", "sku_id", "currency", "tier", "starts_at"),
        CheckConstraint("amount >= 0", name="ck_price_amount"),
    )

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    sku_id: Mapped[uuid.UUID] = fk("skus.id")
    tier: Mapped[str] = mapped_column(String(20), default="RETAIL", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    ends_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    tax_code: Mapped[str] = mapped_column(String(20), default="ZERO", nullable=False)


class Listing(Base, UUIDMixin, TimestampMixin):
    """Per-outlet switches for a SKU: manual suspension and the hide-when-low policy (FR-081, FR-083)."""

    __tablename__ = "listings"
    __table_args__ = (UniqueConstraint("outlet_id", "sku_id", name="uq_listing"),)

    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    sku_id: Mapped[uuid.UUID] = fk("skus.id")
    suspended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hide_low: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
