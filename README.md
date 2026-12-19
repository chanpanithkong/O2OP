# KampuShop O2O (KSO)

Enterprise full-stack implementation of **ICTBMC-KSO-SRS-2026-001** (all 18 modules, Phase 1 + Phase 2, 136 functional requirements). See [docs/TRACEABILITY.md](docs/TRACEABILITY.md) and [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md).

## Architecture
- **Public Storefront & Customer Portal (`frontend-web/`, `:3000` / Nginx `${WEB_PORT:-8080}`)**: Separated Next.js App Router customer app powered live by `GET /api/v1/public/storefront` (multi-merchant discovery by khan/category, verified customer reviews, scheduled combo bundles, trending items, active vouchers, delivery zone fees, table QR `/q/[token]`, shop menu `/s/[slug]`, and customer self-service `/account`) with trilingual `EN / KM / ZH` SVG flag switcher and zero staff bundles.
- **Admin & Operator Console (`frontend-admin/`, `:3001` / Nginx `${ADMIN_PORT:-8081}`)**: Separated Next.js App Router back-office app with period-filtered Recharts Executive Dashboard (`TODAY | 7D | MTD | YTD`), Orders & Kitchen/Packing (with Web Audio alert chimes and 80mm thermal receipt print view), Delivery Zones & Dispatches, POS & Shifts, Catalog & Imports, Shared Inventory, Loyalty, Vouchers & Scheduled Combo Bundles, Payments & Refunds, COD & Settlements, B2B Company Purchasing, Telegram Ops, 2-mode Reports & Double-Entry Journal, and 3-view RBAC Matrix, Partner Integrations (KHQR/SMS/Telegram/Courier) + System Health in Settings.
- **Backend (`backend/`, `:8000`)**: FastAPI, async SQLAlchemy 2.0, PostgreSQL 16 (with Row-Level Security policies in Alembic `0002_phase2_modules`), Redis 7 coordinated sweep worker (`app.worker`), MinIO object storage, Argon2id + JWT refresh rotation, 64/64 exact SRS API contracts, CSV/Excel/A4 PDF exports.
- **Operations & Security**: Automated daily `pg_backup` compressed archives (14-day retention), GitHub Actions CI (`.github/workflows/ci.yml`), and production TLS 1.3 + HSTS Nginx blueprint (`nginx/nginx.tls.conf`).

## Handover Documentation (`docs/`)
Complete trilingual (**EN / KM / ZH**) handover suite (18 files, `.docx` + `.pdf`):
- **Technical Documentation**: `KSO-Technical-Documentation[-KM|-ZH].{docx,pdf}`
- **Setup & Demo Guide**: `KSO-Setup-and-Demo-Guide[-KM|-ZH].{docx,pdf}`
- **User Guide by Role (with live screenshots)**: `KSO-User-Guide-by-Role[-KM|-ZH].{docx,pdf}`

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
# Backend migrations & full acceptance suite (133 tests)
cd backend
.venv/Scripts/python -m alembic history
.venv/Scripts/python -m pytest -v

# Frontend TypeScript checks
pnpm --dir frontend-web exec tsc --noEmit
pnpm --dir frontend-admin exec tsc --noEmit
```
