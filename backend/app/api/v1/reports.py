"""M18 Finance & Audit Reports + System Health & Backup Export (API-060, API-061, FR-125..FR-136)."""
import csv
from datetime import datetime, timedelta
from decimal import Decimal
import hashlib
import io
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import forbidden, not_found
from app.models.auth import AuditLog, DocumentSequence, User
from app.models.b2b import BusinessAccount, Receivable
from app.models.delivery import DeliveryZone
from app.models.loyalty import LoyaltyWallet, Voucher
from app.models.merchant import Merchant, Outlet, Shop
from app.models.money import Payment, Refund, Shift
from app.models.orders import Order, OrderLine, TaxLine
from app.models.reporting import ReportRun
from app.models.settlement import CodEntry, JournalLine, SettlementBatch
from app.models.stock import Balance
from app.models.telegram import BotBinding, TelegramMessage
from app.schemas.common import ok
from app.services import clock
from app.services.common import record_audit_log
from app.services.export_service import render_document_pdf, render_excel_workbook
from app.services.pricing import show

router = APIRouter(tags=["Reports & System"])

REPORT_CATALOG = [
    {"code": "SALES_BY_CHANNEL", "domain": "Sales", "name_en": "Sales by Channel & Outlet", "name_km": "ការលក់តាមបណ្តាញ និងសាខា", "description": "Gross sales, discounts, fees, refunds and net by channel and outlet (FR-125)"},
    {"code": "ORDER_FUNNEL", "domain": "Operations", "name_en": "Order Funnel & Fulfillment Modes", "name_km": "ដំណើរការបញ្ជាទិញ និងវិធីទទួល", "description": "Order counts by source, mode and fulfillment state (FR-126)"},
    {"code": "STOCK_EXCEPTIONS", "domain": "Inventory", "name_en": "Stockouts & Low-Stock Exceptions", "name_km": "ទំនិញអស់ស្តុក និងស្តុកទាប", "description": "Zero-ATP, low stock and count differences by SKU (FR-127)"},
    {"code": "SETTLEMENT_RECON", "domain": "Finance", "name_en": "Cash, Rider COD & KHQR Reconciliation", "name_km": "ការផ្ទៀងផ្ទាត់សាច់ប្រាក់ COD និង KHQR", "description": "Separate shift cash, rider balances, verified KHQR and bank settlements (FR-128)"},
    {"code": "DAILY_SALES_TAX", "domain": "Finance", "name_en": "Daily Sales & Tax Detail", "name_km": "ការលក់ និងពន្ធប្រចាំថ្ងៃ", "description": "Tax basis, rate, exemption and currency-specific totals (FR-129, FR-130)"},
    {"code": "ZONE_PERFORMANCE", "domain": "Delivery", "name_en": "Delivery Zone Performance", "name_km": "ប្រសិទ្ធភាពតំបន់ដឹកជញ្ជូន", "description": "Active delivery zones, fees and revisions (RPT-06)"},
    {"code": "RECEIVABLE_AGING", "domain": "B2B", "name_en": "B2B Receivable Aging", "name_km": "អាយុកាលបំណុលក្រុមហ៊ុន", "description": "Outstanding B2B invoices grouped by currency and due status (RPT-08)"},
    {"code": "REWARDS_LIABILITY", "domain": "Loyalty", "name_en": "Loyalty Rewards Liability", "name_km": "បំណុលពិន្ទុស្មោះត្រង់", "description": "Available and held wallet points across merchants (RPT-16)"},
    {"code": "TELEGRAM_DELIVERY", "domain": "Telegram", "name_en": "Telegram Message Delivery", "name_km": "ការផ្ញើសារតេឡេក្រាម", "description": "Sent, suppressed and blocked logical notifications (RPT-17)"},
]


def _safe_csv_cell(val: Any) -> str:
    """BR-18B: Protect formula-like text cells against CSV/Excel injection."""
    s = "" if val is None else str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


class ReportCreateIn(BaseModel):
    report_type: str = Field(min_length=2, max_length=40)
    shop_id: Optional[uuid.UUID] = None
    outlet_id: Optional[uuid.UUID] = None
    format: str = "csv"  # csv | xlsx | json
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    currency: Optional[str] = None


async def _compute_report(db: AsyncSession, user: CurrentUser, rtype: str, outlet_id: Optional[uuid.UUID], shop_id: Optional[uuid.UUID], date_from: Optional[datetime], date_to: Optional[datetime]) -> tuple[List[str], List[List[Any]]]:
    """Rows of the caller's own shops and outlets only. An outlet always comes with its shop_id."""
    rt = rtype.upper()
    outlets = select(Outlet.id).where(user.outlet_filter(Outlet, "reports", "create"))
    if shop_id:
        outlets = outlets.where(Outlet.shop_id == shop_id)
    if outlet_id:
        outlets = outlets.where(Outlet.id == outlet_id)

    def of_shop(shop_col, outlet_col=None):
        """Records that belong to a shop rather than an outlet; an outlet report keeps the shop's records that name no outlet."""
        cond = user.record_filter(shop_col, outlet_col, "reports", "create")
        if shop_id:
            cond = and_(cond, shop_col == shop_id)
        if outlet_id and outlet_col is not None:
            cond = and_(cond, or_(outlet_col == outlet_id, outlet_col.is_(None)))
        return cond

    if rt == "SALES_BY_CHANNEL":
        stmt = select(Order).where(Order.outlet_id.in_(outlets), Order.fulfillment.notin_(("CANCELLED", "REJECTED", "EXPIRED")))
        if date_from:
            stmt = stmt.where(Order.placed_at >= date_from)
        if date_to:
            stmt = stmt.where(Order.placed_at <= date_to)
        orders = (await db.execute(stmt)).scalars().all()
        buckets: Dict[tuple, Dict[str, Any]] = {}
        for o in orders:
            k = (str(o.outlet_id), o.source, o.currency)
            b = buckets.setdefault(k, {"orders": 0, "gross": Decimal(0), "discount": Decimal(0), "tax": Decimal(0), "net": Decimal(0)})
            b["orders"] += 1
            b["gross"] += o.gross
            b["discount"] += o.discount
            b["tax"] += o.tax
            b["net"] += o.total
        headers = ["Outlet ID", "Channel", "Currency", "Orders", "Gross", "Discount", "Tax", "Net"]
        rows = [[k[0], k[1], k[2], v["orders"], show(v["gross"], k[2]), show(v["discount"], k[2]), show(v["tax"], k[2]), show(v["net"], k[2])] for k, v in buckets.items()]
        return headers, rows

    if rt == "ORDER_FUNNEL":
        stmt = select(Order).where(Order.outlet_id.in_(outlets))
        orders = (await db.execute(stmt)).scalars().all()
        buckets: Dict[tuple, int] = {}
        for o in orders:
            k = (o.source, o.mode, o.fulfillment)
            buckets[k] = buckets.get(k, 0) + 1
        return ["Source", "Mode", "Fulfillment", "Count"], [[k[0], k[1], k[2], v] for k, v in buckets.items()]

    if rt == "STOCK_EXCEPTIONS":
        stmt = select(Balance).where(Balance.outlet_id.in_(outlets))
        bals = (await db.execute(stmt)).scalars().all()
        headers = ["Outlet ID", "SKU ID", "On Hand", "Held", "Blocked", "ATP", "Low Threshold", "Status"]
        rows = []
        for b in bals:
            atp = b.on_hand - b.held - b.blocked - b.buffer
            if atp <= 0 or (b.low_at > 0 and atp <= b.low_at):
                rows.append([str(b.outlet_id), str(b.sku_id), str(b.on_hand), str(b.held), str(b.blocked), str(atp), str(b.low_at), "OUT_OF_STOCK" if atp <= 0 else "LOW_STOCK"])
        return headers, rows

    if rt == "SETTLEMENT_RECON":
        cods = (await db.execute(select(CodEntry).where(CodEntry.outlet_id.in_(outlets)))).scalars().all()
        sets = (await db.execute(select(SettlementBatch).where(of_shop(SettlementBatch.shop_id, SettlementBatch.outlet_id)))).scalars().all()
        headers = ["Type", "Reference", "Currency", "Gross / Due", "Remitted / Credit", "Variance / Remaining", "State"]
        rows = [
            ["RIDER_COD", str(c.order_id), c.currency, show(c.collected, c.currency), show(c.remitted, c.currency), show(max(Decimal(0), c.collected - c.remitted), c.currency), c.state]
            for c in cods
        ] + [
            ["PROVIDER_SETTLEMENT", s.batch_ref, s.currency, show(s.gross_amount, s.currency), show(s.bank_credit, s.currency), show(s.variance, s.currency), "MATCHED" if s.missing_count == 0 else "REVIEW"]
            for s in sets
        ]
        return headers, rows

    if rt == "DAILY_SALES_TAX":
        own = select(TaxLine).join(OrderLine, OrderLine.id == TaxLine.order_line_id).join(Order, Order.id == OrderLine.order_id).where(Order.outlet_id.in_(outlets))
        tlines = (await db.execute(own.order_by(TaxLine.created_at.desc()).limit(500))).scalars().all()
        headers = ["Source ID", "Tax Code", "Rate %", "Inclusive", "Basis", "Tax Amount", "Currency"]
        rows = [[t.event_ref, t.code, str(t.rate), "YES" if t.inclusive else "NO", show(t.basis, t.currency), show(t.amount, t.currency), t.currency] for t in tlines]
        return headers, rows

    if rt == "ZONE_PERFORMANCE":
        zones = (await db.execute(select(DeliveryZone).where(DeliveryZone.outlet_id.in_(outlets)).order_by(DeliveryZone.priority))).scalars().all()
        headers = ["Zone Code", "Name (EN)", "Khan", "Strategy", "Fee", "Currency", "Revision", "Active"]
        rows = [[z.code, z.name_en, z.khan, z.strategy, show(z.fee, z.currency), z.currency, z.revision, "YES" if z.active else "NO"] for z in zones]
        return headers, rows

    if rt == "RECEIVABLE_AGING":
        recs = (await db.execute(select(Receivable).join(BusinessAccount, BusinessAccount.id == Receivable.account_id).where(of_shop(BusinessAccount.shop_id)).order_by(Receivable.due_date))).scalars().all()
        headers = ["Invoice No", "Account ID", "Currency", "Original", "Paid", "Remaining", "Due Date", "State"]
        rows = [[r.invoice_no, str(r.account_id), r.currency, show(r.original_amount, r.currency), show(r.paid_amount, r.currency), show(r.original_amount - r.paid_amount, r.currency), r.due_date.isoformat(), r.state] for r in recs]
        return headers, rows

    if rt == "REWARDS_LIABILITY":
        ws = (await db.execute(select(LoyaltyWallet).where(of_shop(LoyaltyWallet.shop_id)))).scalars().all()
        headers = ["Wallet ID", "Shop ID", "Buyer Ref", "Available Points", "Held Points", "Debt Points"]
        rows = [[str(w.id), str(w.shop_id), w.buyer_ref, w.available, w.held, w.debt] for w in ws]
        return headers, rows

    # TELEGRAM_DELIVERY
    msgs = (await db.execute(select(TelegramMessage).join(BotBinding, BotBinding.id == TelegramMessage.binding_id).where(of_shop(BotBinding.shop_id, BotBinding.outlet_id)).order_by(TelegramMessage.created_at.desc()).limit(200))).scalars().all()
    headers = ["Message ID", "Order ID", "Purpose", "Event Rev", "State", "Sent At"]
    rows = [[str(m.id), str(m.order_id or ""), m.purpose, m.event_rev, m.state, m.sent_at.isoformat() if m.sent_at else ""] for m in msgs]
    return headers, rows


@router.get("/reports")
async def list_reports(user: CurrentUser = Depends(require_permission("reports", "view")), db: AsyncSession = Depends(get_db)):
    runs = (await db.execute(select(ReportRun).where(ReportRun.actor_id == user.id).order_by(ReportRun.created_at.desc()).limit(30))).scalars().all()
    return ok({
        "catalog": REPORT_CATALOG,
        "runs": [
            {
                "id": str(r.id), "report_type": r.report_type, "format": r.format, "state": r.state,
                "cutoff": r.cutoff.isoformat(), "checksum": r.checksum, "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ],
    })


@router.post("/reports", status_code=202)
async def create_report_run(body: ReportCreateIn, user: CurrentUser = Depends(require_permission("reports", "create")), db: AsyncSession = Depends(get_db)):
    """API-060 / FR-125..FR-135: Generate a frozen scoped report run."""
    now = clock.now()
    shop_id = body.shop_id
    if body.outlet_id:
        outlet = await db.get(Outlet, body.outlet_id)
        if not outlet or (shop_id and outlet.shop_id != shop_id):
            raise not_found("Outlet")
        user.require(outlet.shop_id, outlet.id, "reports", "create", "Outlet")
        shop_id = outlet.shop_id
    # The duties this report rests on. They are checked again at download (FR-133).
    scope = sorted({
        (str(d.shop_id), str(d.outlet_id or "")) for d in user.duties
        if d.perms.get("reports", {}).get("can_create") and shop_id in (None, d.shop_id) and (not body.outlet_id or d.covers(shop_id, body.outlet_id))
    })
    if shop_id and not scope:
        raise not_found("Shop")
    headers, rows = await _compute_report(db, user, body.report_type, body.outlet_id, shop_id, body.date_from, body.date_to)
    snapshot = {"headers": headers, "rows": rows}
    payload_str = json.dumps(snapshot, ensure_ascii=False)
    checksum = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()

    run = ReportRun(
        shop_id=shop_id, outlet_id=body.outlet_id, actor_id=user.id, report_type=body.report_type.upper(),
        format=body.format.lower(), filters={"date_from": body.date_from.isoformat() if body.date_from else None, "date_to": body.date_to.isoformat() if body.date_to else None, "currency": body.currency, "scope": scope},
        cutoff=now, state="READY", artifact_ref=payload_str, checksum=checksum, expires_at=now + timedelta(hours=24),
    )
    db.add(run)
    await db.flush()
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="REPORT_CREATE", entity_type="ReportRun", entity_id=str(run.id), shop_id=shop_id)
    await db.commit()
    return ok({"id": str(run.id), "report_type": run.report_type, "state": run.state, "row_count": len(rows), "headers": headers, "rows": rows, "cutoff": run.cutoff.isoformat(), "checksum": checksum})


@router.get("/reports/{run_id}/download")
async def download_report(
    run_id: uuid.UUID,
    fmt: Optional[str] = Query(default=None, alias="format"),
    user: CurrentUser = Depends(require_permission("reports", "export")),
    db: AsyncSession = Depends(get_db),
):
    """API-061 / FR-130 / FR-133 / BR-18B: Re-validate current assignments at download time; export UTF-8 CSV or XLSX."""
    run = await db.get(ReportRun, run_id)
    if not run or run.actor_id != user.id:
        raise not_found("ReportRun")
    if run.expires_at and run.expires_at < clock.now():
        raise forbidden("Report export link has expired")
    # FR-133: every duty the rows came from must still be held. Runs without a stored scope predate shop limits.
    scope = (run.filters or {}).get("scope")
    if scope is None or not all(user.allowed(uuid.UUID(s), uuid.UUID(o) if o else None, "reports", "export") for s, o in scope):
        raise forbidden("You no longer hold an active assignment for this report scope")

    data = json.loads(run.artifact_ref or '{"headers":[],"rows":[]}')
    headers, rows = data.get("headers", []), data.get("rows", [])
    out_fmt = (fmt or run.format or "csv").lower()

    if out_fmt == "xlsx":
        raw = render_excel_workbook(sheet_title=run.report_type, headers=headers, rows=[[_safe_csv_cell(c) for c in r] for r in rows])
        return Response(
            content=raw,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{run.report_type.lower()}_{run.id.hex[:8]}.xlsx"'},
        )

    if out_fmt == "pdf":
        raw_pdf = render_document_pdf(
            title=run.report_type.replace("_", " ").title(),
            subtitle=f"Cutoff: {run.cutoff.isoformat()}",
            org_name="KampuShop O2O",
            org_info="Phnom Penh, Cambodia",
            meta_lines=[("Report ID", str(run.id)), ("Checksum", (run.checksum or "")[:16])],
            headers=headers,
            rows=[[str(c) for c in r] for r in rows],
            totals=[("Total Rows", str(len(rows)))],
        )
        return Response(
            content=raw_pdf,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{run.report_type.lower()}_{run.id.hex[:8]}.pdf"'},
        )

    if out_fmt == "json":
        return ok({"id": str(run.id), "report_type": run.report_type, "cutoff": run.cutoff.isoformat(), "headers": headers, "rows": rows})

    # UTF-8 CSV with BOM for Excel Khmer rendering + formula injection neutralization (FR-130, BR-18B)
    out = io.StringIO()
    out.write("\ufeff")
    writer = csv.writer(out)
    writer.writerow(headers)
    for r in rows:
        writer.writerow([_safe_csv_cell(c) for c in r])
    return Response(
        content=out.getvalue().encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{run.report_type.lower()}_{run.id.hex[:8]}.csv"'},
    )


@router.get("/system/health")
async def system_health(user: CurrentUser = Depends(require_permission("settings", "view")), db: AsyncSession = Depends(get_db)):
    """Operational system health: row counts, document sequences, integrations, and pg_backup archive check."""
    s = get_settings()

    async def cnt(model) -> int:
        return int((await db.execute(select(func.count(model.id)))).scalar() or 0)

    backup_dir = Path(s.BACKUP_DIR)
    backups = sorted([p.name for p in backup_dir.glob("*.dump.gz")], reverse=True) if backup_dir.exists() else []
    seqs = (await db.execute(select(DocumentSequence).order_by(DocumentSequence.doc_type))).scalars().all()

    return ok({
        "status": "HEALTHY",
        "environment": s.ENVIRONMENT,
        "version": s.APP_VERSION,
        "counts": {
            "users": await cnt(User), "merchants": await cnt(Merchant), "shops": await cnt(Shop),
            "outlets": await cnt(Outlet), "orders": await cnt(Order), "payments": await cnt(Payment),
            "business_accounts": await cnt(BusinessAccount), "vouchers": await cnt(Voucher),
            "journal_lines": await cnt(JournalLine), "audit_logs": await cnt(AuditLog),
        },
        "sequences": [{"doc_type": q.doc_type, "year": q.year, "last_number": q.last_number} for q in seqs[:20]],
        "integrations": {
            "DATABASE": {"status": "ONLINE", "driver": s.DATABASE_URL.split("://")[0]},
            "MINIO": {"status": "CONFIGURED" if s.MINIO_ENDPOINT else "LOCAL_DISK", "endpoint": s.MINIO_ENDPOINT or s.UPLOAD_DIR},
            "REDIS": {"status": "CONFIGURED" if s.REDIS_URL else "IN_PROCESS_FALLBACK", "url": bool(s.REDIS_URL)},
            "PG_BACKUP": {"status": "ACTIVE" if backups else "PENDING", "latest": backups[0] if backups else None, "archive_count": len(backups)},
            "TELEGRAM": {"status": "CONFIGURED" if s.TELEGRAM_BOT_TOKEN else "SANDBOX"},
        },
    })


@router.get("/system/backup/export")
async def system_backup_export(user: CurrentUser = Depends(require_permission("settings", "manage")), db: AsyncSession = Depends(get_db)):
    """Download latest pg_backup archive if present, or an on-demand JSON metadata snapshot."""
    s = get_settings()
    backup_dir = Path(s.BACKUP_DIR)
    if backup_dir.exists():
        dumps = sorted(backup_dir.glob("*.dump.gz"), key=lambda p: p.stat().st_mtime, reverse=True)
        if dumps:
            latest = dumps[0]
            return Response(
                content=latest.read_bytes(),
                media_type="application/gzip",
                headers={"Content-Disposition": f'attachment; filename="{latest.name}"'},
            )
    snap = {"exported_at": clock.now().isoformat(), "service": s.APP_NAME, "version": s.APP_VERSION, "note": "No pg_dump archive found in local SQLite dev mode"}
    return Response(
        content=json.dumps(snap, indent=2).encode("utf-8"),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="kampushop_snapshot.json"'},
    )
