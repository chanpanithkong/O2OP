"""Import every model module here so Base.metadata sees all tables (used by create_all and Alembic)."""
from app.models.auth import (
    Attachment,
    AuditLog,
    BackgroundJobRun,
    Branch,
    DocumentSequence,
    LoginHistory,
    Notification,
    RefreshToken,
    Role,
    RolePermission,
    SystemSetting,
    TaxCode,
    Tenant,
    User,
)

from sqlalchemy import event as _event  # noqa: E402

from app.models import b2b, catalog, delivery, identity, loyalty, merchant, money, orders, promotions, reporting, reviews, selling, settlement, stock, telegram  # noqa: E402,F401


def _append_only(mapper, connection, target):
    raise RuntimeError(f"{type(target).__name__} rows are append-only (NFR-022)")


for _model in (AuditLog, orders.OrderEvent, stock.Movement, stock.StockEvent, money.CashMove, merchant.MerchantDecision, settlement.JournalLine, loyalty.PointEvent):
    _event.listen(_model, "before_update", _append_only)
    _event.listen(_model, "before_delete", _append_only)

# __MODULE_MODEL_IMPORTS__  (add: from app.models.<module> import ...)

__all__ = [
    "Attachment",
    "AuditLog",
    "BackgroundJobRun",
    "Branch",
    "DocumentSequence",
    "LoginHistory",
    "Notification",
    "RefreshToken",
    "Role",
    "RolePermission",
    "SystemSetting",
    "TaxCode",
    "Tenant",
    "User",
]
