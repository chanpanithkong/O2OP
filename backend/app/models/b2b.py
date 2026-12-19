"""M08 company purchasing (B2B accounts, contract pricing, POs, trade credit, receivables, statements)."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from sqlalchemy import Boolean, CheckConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONType, Money, TimestampMixin, UTCDateTime, UUIDMixin, VersionMixin, fk


class BusinessAccount(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "business_accounts"
    __table_args__ = (
        CheckConstraint("credit_limit >= 0", name="ck_b2b_credit_limit"),
        CheckConstraint("credit_used >= 0", name="ck_b2b_credit_used"),
    )

    shop_id: Mapped[uuid.UUID] = fk("shops.id")
    company_name: Mapped[str] = mapped_column(String(120), nullable=False)
    registration_no: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    tier: Mapped[str] = mapped_column(String(30), default="STANDARD", nullable=False)
    credit_limit: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    credit_used: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    terms_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    state: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False, index=True)  # PENDING | ACTIVE | SUSPENDED
    evidence_ref: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    reviewed_by: Mapped[Optional[uuid.UUID]] = fk("users.id", nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class CompanyMember(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "company_members"
    __table_args__ = (UniqueConstraint("account_id", "identity_ref", name="uq_company_member"),)

    account_id: Mapped[uuid.UUID] = fk("business_accounts.id", "CASCADE")
    identity_ref: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    duty: Mapped[str] = mapped_column(String(20), default="REQUESTER", nullable=False)  # REQUESTER | APPROVER | ADMIN
    spend_limit: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ContractPrice(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "contract_prices"
    __table_args__ = (UniqueConstraint("account_id", "sku_id", "min_cases", name="uq_contract_price_tier"),)

    account_id: Mapped[uuid.UUID] = fk("business_accounts.id", "CASCADE")
    sku_id: Mapped[uuid.UUID] = fk("skus.id")
    min_cases: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    units_per_case: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Money, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    effective_from: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    effective_to: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PurchaseOrder(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "purchase_orders"
    __table_args__ = (UniqueConstraint("account_id", "po_number", name="uq_po_number"),)

    account_id: Mapped[uuid.UUID] = fk("business_accounts.id")
    outlet_id: Mapped[uuid.UUID] = fk("outlets.id")
    po_number: Mapped[str] = mapped_column(String(60), nullable=False)
    requester_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    approver_ref: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    order_id: Mapped[Optional[uuid.UUID]] = fk("orders.id", nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    revision_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    lines: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    state: Mapped[str] = mapped_column(String(20), default="PENDING_APPROVAL", nullable=False, index=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Receivable(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "receivables"
    __table_args__ = (
        UniqueConstraint("order_id", name="uq_receivable_order"),
        UniqueConstraint("invoice_no", name="uq_receivable_invoice"),
    )

    account_id: Mapped[uuid.UUID] = fk("business_accounts.id")
    order_id: Mapped[Optional[uuid.UUID]] = fk("orders.id", nullable=True)
    invoice_no: Mapped[str] = mapped_column(String(50), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    original_amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    due_date: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    state: Mapped[str] = mapped_column(String(12), default="OPEN", nullable=False, index=True)  # OPEN | PARTIAL | PAID


class ReceivableAllocation(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "allocations"

    receivable_id: Mapped[uuid.UUID] = fk("receivables.id")
    account_id: Mapped[uuid.UUID] = fk("business_accounts.id")
    receipt_ref: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    allocated_by: Mapped[uuid.UUID] = fk("users.id")
    allocated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class AccountStatement(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "statements"
    __table_args__ = (UniqueConstraint("account_id", "period_key", "currency", "version_no", name="uq_statement_period"),)

    account_id: Mapped[uuid.UUID] = fk("business_accounts.id")
    period_key: Mapped[str] = mapped_column(String(40), nullable=False)
    period_from: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    period_to: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    opening_balance: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    billed_total: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    paid_total: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    closing_balance: Mapped[Decimal] = mapped_column(Money, default=Decimal(0), nullable=False)
    lines: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    generated_by: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
