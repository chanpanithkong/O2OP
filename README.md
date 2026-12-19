# KampuShop O2O (KSO)

Enterprise full-stack implementation of **ICTBMC-KSO-SRS-2026-001** (all 18 modules, Phase 1 + Phase 2, 136 functional requirements). See [docs/TRACEABILITY.md](docs/TRACEABILITY.md) and [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md).

## Architecture
- **Public Storefront (`frontend-web/`, `:3000` / Nginx `:8080`)**: Separated Next.js App Router customer app powered live by `GET /api/v1/public/storefront` (published shops, trending items, active vouchers, delivery zone fees, table QR `/q/[token]`, shop menu `/s/[slug]`) with trilingual `EN / KM / ZH` SVG flag switcher and zero staff bundles.
- **Admin & Operator Console (`frontend-admin/`, `:3001` / Nginx `:8081`)**: Separated Next.js App Router back-office app with period-filtered Recharts Executive Dashboard (`TODAY | 7D | MTD | YTD`), Orders, Kitchen/Packing, Delivery Zones & Dispatches, POS & Shifts, Catalog & Imports, Shared Inventory, Loyalty & Vouchers, Payments & Refunds, COD & Settlements, B2B Company Purchasing, Telegram Ops, 2-mode Reports & Double-Entry Journal, and 3-view RBAC Matrix + System Health in Settings.
- **Backend (`backend/`, `:8000`)**: FastAPI, async SQLAlchemy 2.0, PostgreSQL 16 (with Row-Level Security policies in Alembic `0002_phase2_modules`), Redis 7 coordinated sweep worker (`app.worker`), MinIO object storage, Argon2id + JWT refresh rotation, CSV/Excel/A4 PDF exports.
- **Automated Backups (`pg_backup`)**: Daily compressed `pg_dump` archives with 14-day retention mounted into `backend` for `/api/v1/system/health` and `/api/v1/system/backup/export`.

## Quick Start (Docker Compose)
```bash
docker compose up -d --build
```
- **Public Storefront**: http://localhost:8080
- **Admin Console**: http://localhost:8081/login
- **API Docs**: http://localhost:8081/docs
- **Health Check**: http://localhost:8080/health/ready

## Seeded Demo Accounts (Development)
| Role | Username | Password |
|---|---|---|
| Super Admin | `admin` | `Admin@2026!` |
| Merchant Owner | `owner` | `Owner@2026!` |
| Cashier | `cashier` | `Cashier@2026!` |
| Kitchen / Packing | `kitchen` | `Kitchen@2026!` |
| Finance Officer | `finance` | `Finance@2026!` |

## Verification Commands
```bash
# Backend migrations & full acceptance suite (128 tests)
cd backend
.venv/Scripts/python -m alembic history
.venv/Scripts/python -m pytest -v

# Frontend TypeScript checks
pnpm --dir frontend-web exec tsc --noEmit
pnpm --dir frontend-admin exec tsc --noEmit
```
