"""Phase 2 modules (M06, M08, M15, M16, M17, M18) and PostgreSQL RLS policies.

Revision ID: 0002_phase2_modules
Revises: 0001_baseline
Create Date: 2026-12-19
"""
from alembic import op
from sqlalchemy import text
from app.core.database import Base
import app.models  # noqa: F401

revision = "0002_phase2_modules"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None

RLS_SHOP_TABLES = (
    "orders",
    "business_accounts",
    "wallets",
    "vouchers",
    "settlements",
    "journal_lines",
    "bot_bindings",
)


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)
    if bind.dialect.name == "postgresql":
        for tbl in RLS_SHOP_TABLES:
            bind.execute(text(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY"))
            bind.execute(
                text(
                    f"DO $$ BEGIN "
                    f"CREATE POLICY {tbl}_shop_isolation ON {tbl} "
                    f"USING (current_setting('app.current_shop_id', true) IS NULL "
                    f"OR current_setting('app.current_shop_id', true) = '' "
                    f"OR shop_id::text = current_setting('app.current_shop_id', true)); "
                    f"EXCEPTION WHEN duplicate_object THEN NULL; END $$;"
                )
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in RLS_SHOP_TABLES:
            bind.execute(text(f"DROP POLICY IF EXISTS {tbl}_shop_isolation ON {tbl}"))
            bind.execute(text(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY"))
