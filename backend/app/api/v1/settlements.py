"""M15 COD Remittances, Provider Settlement Reconciliation, and Double-Entry Journal (API-043, API-048, FR-103..FR-108, FR-136)."""
from decimal import Decimal
import hashlib
import json
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import bad_request, conflict, not_found
from app.models.merchant import Outlet, Shop
from app.models.money import CashMove, Payment, Shift
from app.models.orders import Order
from app.models.settlement import CodEntry, CodRemittance, JournalLine
from app.models.settlement import SettlementBatch
from app.schemas.common import ok
from app.services import clock
from app.services.common import record_audit_log
from app.services.pricing import show
from app.services.tx import lock, next_daily_number

router = APIRouter(tags=["Settlements & Journal"])


class CodRemittanceIn(BaseModel):
    shift_id: uuid.UUID
    rider_id: uuid.UUID
    entry_ids: List[uuid.UUID] = Field(min_length=1)
    counted_amount: Decimal = Field(gt=0)


class SettlementLineIn(BaseModel):
    transfer_ref: str
    gross: Decimal = Field(ge=0)
    refund: Decimal = Field(default=Decimal(0), ge=0)
    fee: Decimal = Field(default=Decimal(0), ge=0)


class SettlementImportIn(BaseModel):
    shop_id: uuid.UUID
    outlet_id: Optional[uuid.UUID] = None
    provider: str = "sandbox"
    batch_ref: str = Field(min_length=2, max_length=80)
    currency: str = "KHR"
    bank_credit: Decimal = Field(ge=0)
    lines: List[SettlementLineIn] = Field(min_length=1)


class JournalAdjustmentIn(BaseModel):
    shop_id: uuid.UUID
    outlet_id: Optional[uuid.UUID] = None
    prior_line_id: Optional[uuid.UUID] = None
    currency: str = "KHR"
    debit_account_code: str = "4010"
    debit_account_name: str = "Sales Returns & Adjustments"
    credit_account_code: str = "1010"
    credit_account_name: str = "Cash & KHQR Clearing"
    amount: Decimal = Field(gt=0)
    source_ref: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=2, max_length=300)


async def _in_shop(db: AsyncSession, shop_id: uuid.UUID, outlet_id: Optional[uuid.UUID]) -> None:
    """An outlet named beside a shop has to be one of that shop's."""
    if outlet_id:
        outlet = await db.get(Outlet, outlet_id)
        if not outlet or outlet.shop_id != shop_id:
            raise not_found("Outlet")


@router.get("/cod/entries")
async def list_cod_entries(outlet_id: Optional[uuid.UUID] = None, user: CurrentUser = Depends(require_permission("settlements", "view")), db: AsyncSession = Depends(get_db)):
    stmt = select(CodEntry).join(Outlet, Outlet.id == CodEntry.outlet_id).where(user.outlet_filter(Outlet, "settlements"))
    if outlet_id:
        stmt = stmt.where(CodEntry.outlet_id == outlet_id)
    rows = (await db.execute(stmt.order_by(CodEntry.created_at.desc()).limit(100))).scalars().all()
    return ok([
        {
            "id": str(c.id), "outlet_id": str(c.outlet_id), "order_id": str(c.order_id), "rider_id": str(c.rider_id),
            "due": show(c.due, c.currency), "collected": show(c.collected, c.currency),
            "remitted": show(c.remitted, c.currency), "remaining": show(max(Decimal(0), c.collected - c.remitted), c.currency),
            "currency": c.currency, "state": c.state,
        }
        for c in rows
    ])


@router.post("/cod/remittances", status_code=201)
async def record_cod_remittance(body: CodRemittanceIn, user: CurrentUser = Depends(require_permission("settlements", "create")), db: AsyncSession = Depends(get_db)):
    """API-043 / FR-104 / BR-15A / BR-15B: Counted rider cash handoff against an open shift; retains partial unremitted balance."""
    shift = await lock(db, Shift, body.shift_id, "Shift")
    drawer = await db.get(Outlet, shift.outlet_id)
    user.require(drawer.shop_id, drawer.id, "settlements", "create", "Shift")
    if shift.state != "OPEN":
        raise conflict("SHIFT_NOT_OPEN", "COD remittance requires an OPEN drawer shift")

    entries = []
    expected = Decimal(0)
    for eid in body.entry_ids:
        entry = await lock(db, CodEntry, eid, "CodEntry")
        source = await db.get(Outlet, entry.outlet_id)
        user.require(source.shop_id, source.id, "settlements", "create", "CodEntry")
        if source.shop_id != drawer.shop_id:
            raise not_found("CodEntry")
        if entry.rider_id != body.rider_id:
            raise bad_request("RIDER_MISMATCH", f"COD entry {eid} belongs to a different rider")
        if entry.currency != shift.currency:
            raise bad_request("CURRENCY_MISMATCH", "COD currency must match drawer shift currency")
        unremitted = max(Decimal(0), entry.collected - entry.remitted)
        expected += unremitted
        entries.append(entry)

    if expected <= 0:
        raise conflict("NOTHING_TO_REMIT", "Selected COD entries have no unremitted balance")

    # Apply counted cash across entries in order; retain any unremitted shortage (BR-15B)
    remaining_cash = body.counted_amount
    for entry in entries:
        owe = max(Decimal(0), entry.collected - entry.remitted)
        apply_amt = min(owe, remaining_cash)
        entry.remitted += apply_amt
        remaining_cash -= apply_amt
        entry.state = "SETTLED" if entry.remitted >= entry.collected else ("PARTIAL" if entry.remitted > 0 else "OPEN")
        entry.version += 1

    shortage = max(Decimal(0), expected - body.counted_amount)
    rem = CodRemittance(
        outlet_id=shift.outlet_id, shift_id=shift.id, rider_id=body.rider_id, cashier_id=user.id,
        expected_amount=expected, counted_amount=body.counted_amount, shortage=shortage,
        currency=shift.currency, entry_ids=[str(e.id) for e in entries], remitted_at=clock.now(),
    )
    db.add(rem)
    await db.flush()

    # BR-15A: Custody handoff into drawer (not new sales!)
    shift.last_seq += 1
    db.add(CashMove(
        shift_id=shift.id, seq=shift.last_seq, direction="IN", amount=body.counted_amount,
        kind="COD_REMIT", source_ref=f"cod:{rem.id}",
    ))
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="COD_REMIT", entity_type="CodRemittance", entity_id=str(rem.id))
    await db.commit()
    return ok({
        "id": str(rem.id), "shift_id": str(shift.id), "expected_amount": show(expected, shift.currency),
        "counted_amount": show(body.counted_amount, shift.currency), "shortage": show(shortage, shift.currency),
        "remaining_rider_liability": show(shortage, shift.currency), "currency": shift.currency,
    })


@router.get("/settlements")
async def list_settlements(user: CurrentUser = Depends(require_permission("settlements", "view")), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(SettlementBatch).where(user.record_filter(SettlementBatch.shop_id, SettlementBatch.outlet_id, "settlements")).order_by(SettlementBatch.imported_at.desc()).limit(50))).scalars().all()
    return ok([
        {
            "id": str(s.id), "provider": s.provider, "batch_ref": s.batch_ref, "currency": s.currency,
            "gross_amount": show(s.gross_amount, s.currency), "refunds_amount": show(s.refunds_amount, s.currency),
            "fees_amount": show(s.fees_amount, s.currency), "expected_credit": show(s.expected_credit, s.currency),
            "bank_credit": show(s.bank_credit, s.currency), "variance": show(s.variance, s.currency),
            "matched_count": s.matched_count, "missing_count": s.missing_count, "imported_at": s.imported_at.isoformat(),
        }
        for s in rows
    ])


@router.post("/settlements/import", status_code=201)
async def import_settlement(body: SettlementImportIn, user: CurrentUser = Depends(require_permission("settlements", "approve")), db: AsyncSession = Depends(get_db)):
    """API-048 / FR-107 / RPT-15: Match provider gross payments, refunds, fees and bank credit."""
    shop = await db.get(Shop, body.shop_id)
    if not shop:
        raise not_found("Shop")
    user.require(shop.id, body.outlet_id, "settlements", "approve", "Shop")
    await _in_shop(db, shop.id, body.outlet_id)

    gross = sum((l.gross for l in body.lines), Decimal(0))
    refunds = sum((l.refund for l in body.lines), Decimal(0))
    fees = sum((l.fee for l in body.lines), Decimal(0))
    expected_credit = gross - refunds - fees
    variance = body.bank_credit - expected_credit

    matched, missing = [], []
    for l in body.lines:
        p = (await db.execute(select(Payment).join(Order, Order.id == Payment.order_id).where(Payment.transfer_ref == l.transfer_ref, Order.shop_id == shop.id))).scalars().first()
        if p:
            matched.append({"transfer_ref": l.transfer_ref, "payment_id": str(p.id), "gross": show(l.gross, body.currency)})
        else:
            missing.append({"transfer_ref": l.transfer_ref, "gross": show(l.gross, body.currency)})

    checksum = hashlib.sha256(json.dumps([l.model_dump(mode="json") for l in body.lines], sort_keys=True).encode()).hexdigest()
    batch = SettlementBatch(
        shop_id=shop.id, outlet_id=body.outlet_id, provider=body.provider, batch_ref=body.batch_ref.strip(),
        checksum=checksum, currency=body.currency.upper(), gross_amount=gross, refunds_amount=refunds, fees_amount=fees,
        expected_credit=expected_credit, bank_credit=body.bank_credit, variance=variance,
        matched_count=len(matched), missing_count=len(missing),
        details={"matched": matched, "missing": missing}, imported_by=user.id, imported_at=clock.now(),
    )
    db.add(batch)
    await db.flush()
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="IMPORT_SETTLEMENT", entity_type="SettlementBatch", entity_id=str(batch.id), shop_id=shop.id)
    await db.commit()
    return ok({
        "id": str(batch.id), "batch_ref": batch.batch_ref, "currency": batch.currency,
        "gross_amount": show(gross, batch.currency), "refunds_amount": show(refunds, batch.currency),
        "fees_amount": show(fees, batch.currency), "expected_credit": show(expected_credit, batch.currency),
        "bank_credit": show(body.bank_credit, batch.currency), "variance": show(variance, batch.currency),
        "matched_count": len(matched), "missing_count": len(missing), "missing": missing,
    })


@router.get("/journal")
async def list_journal(currency: Optional[str] = None, user: CurrentUser = Depends(require_permission("reports", "view")), db: AsyncSession = Depends(get_db)):
    """Double-entry journal lines + live Trial Balance equality check per currency (FR-135, FR-136)."""
    stmt = select(JournalLine).where(user.record_filter(JournalLine.shop_id, JournalLine.outlet_id, "reports")).order_by(JournalLine.entry_date.desc(), JournalLine.entry_no.desc())
    if currency:
        stmt = stmt.where(JournalLine.currency == currency.upper())
    rows = (await db.execute(stmt.limit(200))).scalars().all()

    totals: Dict[str, Dict[str, Decimal]] = {}
    for r in rows:
        t = totals.setdefault(r.currency, {"debit": Decimal(0), "credit": Decimal(0)})
        t["debit"] += r.debit
        t["credit"] += r.credit

    trial_balance = [
        {
            "currency": cur, "total_debit": show(v["debit"], cur), "total_credit": show(v["credit"], cur),
            "balanced": v["debit"] == v["credit"],
        }
        for cur, v in totals.items()
    ]
    return ok({
        "trial_balance": trial_balance,
        "balanced": all(t["balanced"] for t in trial_balance) if trial_balance else True,
        "lines": [
            {
                "id": str(r.id), "entry_no": r.entry_no, "entry_date": r.entry_date.isoformat(),
                "account_code": r.account_code, "account_name": r.account_name,
                "debit": show(r.debit, r.currency), "credit": show(r.credit, r.currency),
                "currency": r.currency, "source_type": r.source_type, "source_ref": r.source_ref,
                "prior_line_id": str(r.prior_line_id) if r.prior_line_id else None, "description": r.description,
            }
            for r in rows
        ],
    })


@router.post("/journal/adjustments", status_code=201)
async def create_journal_adjustment(body: JournalAdjustmentIn, user: CurrentUser = Depends(require_permission("settlements", "approve")), db: AsyncSession = Depends(get_db)):
    """FR-136: Post-close adjustment linked to original entry (never mutating closed rows)."""
    user.require(body.shop_id, body.outlet_id, "settlements", "approve", "Shop")
    await _in_shop(db, body.shop_id, body.outlet_id)
    if body.prior_line_id:
        prior = await db.get(JournalLine, body.prior_line_id)
        if not prior or prior.shop_id != body.shop_id:
            raise not_found("JournalLine")
        user.require(prior.shop_id, prior.outlet_id, "settlements", "approve", "JournalLine")
    entry_no = await next_daily_number(db, f"JE-{body.shop_id.hex[:10]}", "JE-ADJ", "Asia/Phnom_Penh")
    now = clock.now()
    cur = body.currency.upper()
    dr = JournalLine(
        shop_id=body.shop_id, outlet_id=body.outlet_id, entry_no=entry_no, entry_date=now,
        account_code=body.debit_account_code, account_name=body.debit_account_name,
        debit=body.amount, credit=Decimal(0), currency=cur, source_type="ADJUSTMENT",
        source_ref=body.source_ref, prior_line_id=body.prior_line_id, description=body.description,
    )
    cr = JournalLine(
        shop_id=body.shop_id, outlet_id=body.outlet_id, entry_no=entry_no, entry_date=now,
        account_code=body.credit_account_code, account_name=body.credit_account_name,
        debit=Decimal(0), credit=body.amount, currency=cur, source_type="ADJUSTMENT",
        source_ref=body.source_ref, prior_line_id=body.prior_line_id, description=body.description,
    )
    db.add_all([dr, cr])
    await db.flush()
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="JOURNAL_ADJUST", entity_type="JournalLine", entity_id=entry_no, shop_id=body.shop_id)
    await db.commit()
    return ok({"entry_no": entry_no, "debit_id": str(dr.id), "credit_id": str(cr.id), "prior_line_id": str(body.prior_line_id) if body.prior_line_id else None, "amount": show(body.amount, cur), "currency": cur})
