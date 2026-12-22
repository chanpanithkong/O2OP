"""M08 Company Purchasing (B2B accounts, contract pricing, PO approvals, trade credit, receivables, statements)."""
from datetime import datetime, timedelta
from decimal import Decimal
import hashlib
import json
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import bad_request, conflict, forbidden, not_found
from app.models.b2b import AccountStatement, BusinessAccount, CompanyMember, ContractPrice, PurchaseOrder, Receivable, ReceivableAllocation
from app.models.catalog import Sku
from app.models.merchant import Outlet, Shop
from app.models.stock import Balance
from app.schemas.common import ok
from app.services import clock
from app.services.common import record_audit_log
from app.services.pricing import show
from app.services.tx import lock, next_daily_number

router = APIRouter(tags=["B2B Purchasing"])


def _hash_po(po_number: str, lines: List[Dict[str, Any]], total: Decimal) -> str:
    raw = json.dumps({"po": po_number, "lines": lines, "total": str(total)}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _acc_out(a: BusinessAccount) -> Dict[str, Any]:
    return {
        "id": str(a.id), "shop_id": str(a.shop_id), "company_name": a.company_name, "registration_no": a.registration_no,
        "tier": a.tier, "credit_limit": show(a.credit_limit, a.currency), "credit_used": show(a.credit_used, a.currency),
        "credit_available": show(max(Decimal(0), a.credit_limit - a.credit_used), a.currency),
        "currency": a.currency, "terms_days": a.terms_days, "state": a.state,
    }


async def _account(db: AsyncSession, user: CurrentUser, account_id: uuid.UUID, action: str, outlet_id: Optional[uuid.UUID] = None, what: str = "BusinessAccount") -> BusinessAccount:
    """The account, if the caller's duty covers its shop; otherwise the record they asked for does not exist for them."""
    acc = await db.get(BusinessAccount, account_id)
    if not acc:
        raise not_found(what)
    user.require(acc.shop_id, outlet_id, "b2b", action, what)
    return acc


class AccountIn(BaseModel):
    shop_id: uuid.UUID
    company_name: str = Field(min_length=2, max_length=120)
    registration_no: str = ""
    tier: str = "WHOLESALE"
    credit_limit: Decimal = Field(ge=0)
    currency: str = "USD"
    terms_days: int = Field(default=30, ge=0, le=180)
    evidence_ref: Optional[str] = None
    auto_activate: bool = True


class MemberIn(BaseModel):
    identity_ref: str = Field(min_length=2, max_length=80)
    full_name: str = ""
    duty: str = "REQUESTER"  # REQUESTER | APPROVER | ADMIN
    spend_limit: Decimal = Field(default=Decimal(0), ge=0)


class ContractPriceIn(BaseModel):
    sku_id: uuid.UUID
    min_cases: int = Field(default=1, ge=1)
    units_per_case: int = Field(default=6, ge=1)
    unit_price: Decimal = Field(gt=0)
    currency: str = "USD"


class PoLineIn(BaseModel):
    sku_id: uuid.UUID
    cases: int = Field(ge=1)


class PoIn(BaseModel):
    account_id: uuid.UUID
    outlet_id: uuid.UUID
    po_number: str = Field(min_length=2, max_length=60)
    requester_ref: Optional[str] = None
    lines: List[PoLineIn] = Field(min_length=1)
    notes: Optional[str] = None


class PoApproveIn(BaseModel):
    approver_ref: Optional[str] = None
    revision_hash: str


class AllocationIn(BaseModel):
    receipt_ref: str = Field(min_length=2, max_length=80)
    amount: Decimal = Field(gt=0)


@router.get("/business/accounts")
async def list_accounts(user: CurrentUser = Depends(require_permission("b2b", "view")), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(BusinessAccount).where(user.record_filter(BusinessAccount.shop_id, None, "b2b")).order_by(BusinessAccount.created_at.desc()))).scalars().all()
    return ok([_acc_out(a) for a in rows])


@router.post("/business/accounts", status_code=201)
async def create_account(body: AccountIn, user: CurrentUser = Depends(require_permission("b2b", "create")), db: AsyncSession = Depends(get_db)):
    """API-055: Create & review a verified company account."""
    shop = await db.get(Shop, body.shop_id)
    if not shop:
        raise not_found("Shop")
    user.require(shop.id, None, "b2b", "create", "Shop")
    now = clock.now()
    acc = BusinessAccount(
        shop_id=body.shop_id, company_name=body.company_name.strip(), registration_no=body.registration_no.strip(),
        tier=body.tier.upper(), credit_limit=body.credit_limit, credit_used=Decimal(0), currency=body.currency.upper(),
        terms_days=body.terms_days, state="ACTIVE" if body.auto_activate else "PENDING",
        evidence_ref=body.evidence_ref, reviewed_by=user.id if body.auto_activate else None,
        reviewed_at=now if body.auto_activate else None,
    )
    db.add(acc)
    await db.flush()
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="CREATE", entity_type="BusinessAccount", entity_id=str(acc.id), shop_id=shop.id)
    await db.commit()
    return ok(_acc_out(acc))


@router.post("/business/accounts/{account_id}/members", status_code=201)
async def add_member(account_id: uuid.UUID, body: MemberIn, user: CurrentUser = Depends(require_permission("b2b", "update")), db: AsyncSession = Depends(get_db)):
    acc = await _account(db, user, account_id, "update")
    m = CompanyMember(account_id=account_id, identity_ref=body.identity_ref.strip(), full_name=body.full_name.strip(), duty=body.duty.upper(), spend_limit=body.spend_limit)
    db.add(m)
    await db.flush()
    await db.commit()
    return ok({"id": str(m.id), "account_id": str(account_id), "identity_ref": m.identity_ref, "duty": m.duty, "spend_limit": show(m.spend_limit, acc.currency)})


@router.post("/business/accounts/{account_id}/contract-prices", status_code=201)
async def add_contract_price(account_id: uuid.UUID, body: ContractPriceIn, user: CurrentUser = Depends(require_permission("b2b", "update")), db: AsyncSession = Depends(get_db)):
    acc = await _account(db, user, account_id, "update")
    sku = await db.get(Sku, body.sku_id)
    if not sku or sku.shop_id != acc.shop_id:
        raise not_found("Sku")
    cp = ContractPrice(
        account_id=account_id, sku_id=body.sku_id, min_cases=body.min_cases, units_per_case=body.units_per_case,
        unit_price=body.unit_price, currency=body.currency.upper(), effective_from=clock.now(),
    )
    db.add(cp)
    await db.flush()
    await db.commit()
    return ok({"id": str(cp.id), "sku_id": str(cp.sku_id), "min_cases": cp.min_cases, "units_per_case": cp.units_per_case, "unit_price": show(cp.unit_price, cp.currency), "currency": cp.currency})


@router.get("/business/accounts/{account_id}/contract-prices")
async def get_contract_prices(
    account_id: uuid.UUID,
    identity_ref: Optional[str] = Query(default=None),
    user: CurrentUser = Depends(require_permission("b2b", "view")),
    db: AsyncSession = Depends(get_db),
):
    """FR-049: Restricted price lists — consumers without membership cannot read company rates."""
    acc = await _account(db, user, account_id, "view")
    if identity_ref and not user.allowed(acc.shop_id, None, "b2b", "manage"):
        member = (await db.execute(select(CompanyMember).where(CompanyMember.account_id == account_id, CompanyMember.identity_ref == identity_ref, CompanyMember.active == True))).scalar_one_or_none()  # noqa: E712
        if not member:
            raise forbidden("Company contract prices are restricted to verified account members")
    rows = (await db.execute(select(ContractPrice).where(ContractPrice.account_id == account_id, ContractPrice.active == True))).scalars().all()  # noqa: E712
    return ok([
        {"id": str(c.id), "sku_id": str(c.sku_id), "min_cases": c.min_cases, "units_per_case": c.units_per_case, "unit_price": show(c.unit_price, c.currency), "currency": c.currency}
        for c in rows
    ])


@router.get("/business/purchase-orders")
async def list_pos(account_id: Optional[uuid.UUID] = None, user: CurrentUser = Depends(require_permission("b2b", "view")), db: AsyncSession = Depends(get_db)):
    mine = user.record_filter(BusinessAccount.shop_id, PurchaseOrder.outlet_id, "b2b")
    stmt = select(PurchaseOrder).join(BusinessAccount, BusinessAccount.id == PurchaseOrder.account_id).where(mine).order_by(PurchaseOrder.created_at.desc())
    if account_id:
        stmt = stmt.where(PurchaseOrder.account_id == account_id)
    rows = (await db.execute(stmt.limit(100))).scalars().all()
    return ok([
        {
            "id": str(p.id), "account_id": str(p.account_id), "outlet_id": str(p.outlet_id), "po_number": p.po_number,
            "requester_ref": p.requester_ref, "approver_ref": p.approver_ref, "currency": p.currency,
            "total_amount": show(p.total_amount, p.currency), "revision_hash": p.revision_hash, "state": p.state,
            "lines": p.lines, "created_at": p.created_at.isoformat(),
        }
        for p in rows
    ])


@router.post("/business/purchase-orders", status_code=201)
async def create_po(body: PoIn, user: CurrentUser = Depends(require_permission("b2b", "create")), db: AsyncSession = Depends(get_db)):
    """API-056: Validate case minimums, base-unit conversion, stock ATP, and spend ceiling (FR-050, FR-051)."""
    await _account(db, user, body.account_id, "create", body.outlet_id)
    acc = await lock(db, BusinessAccount, body.account_id, "BusinessAccount")
    if acc.state != "ACTIVE":
        raise conflict("ACCOUNT_NOT_ACTIVE", "Business account must be active to place purchase orders")
    outlet = await db.get(Outlet, body.outlet_id)
    if not outlet or outlet.shop_id != acc.shop_id:
        raise not_found("Outlet")

    req_ref = body.requester_ref or f"user:{user.id}"
    member = (await db.execute(select(CompanyMember).where(CompanyMember.account_id == acc.id, CompanyMember.identity_ref == req_ref, CompanyMember.active == True))).scalar_one_or_none()  # noqa: E712

    computed_lines: List[Dict[str, Any]] = []
    total = Decimal(0)
    for ln in body.lines:
        cp = (await db.execute(
            select(ContractPrice).where(ContractPrice.account_id == acc.id, ContractPrice.sku_id == ln.sku_id, ContractPrice.active == True).order_by(ContractPrice.min_cases.desc())  # noqa: E712
        )).scalars().first()
        if not cp:
            raise bad_request("NO_CONTRACT_PRICE", f"No active contract price for SKU {ln.sku_id}")
        if ln.cases < cp.min_cases:
            raise bad_request("MIN_CASES_NOT_MET", f"Minimum order is {cp.min_cases} cases for this SKU")
        base_units = ln.cases * cp.units_per_case
        # FR-050 / BR-08B: check base-unit ATP availability
        bal = (await db.execute(select(Balance).where(Balance.outlet_id == outlet.id, Balance.sku_id == ln.sku_id))).scalar_one_or_none()
        if bal is not None:
            atp = bal.on_hand - bal.held - bal.blocked - bal.buffer
            if atp < Decimal(base_units):
                raise conflict("INSUFFICIENT_STOCK", f"Requires {base_units} base units ({ln.cases} cases x {cp.units_per_case}), only {int(atp)} available")
        line_total = cp.unit_price * Decimal(base_units)
        total += line_total
        computed_lines.append({
            "sku_id": str(ln.sku_id), "cases": ln.cases, "units_per_case": cp.units_per_case,
            "base_units": base_units, "unit_price": show(cp.unit_price, acc.currency), "line_total": show(line_total, acc.currency),
        })

    # FR-051: approval ceiling check
    needs_approval = True
    if member and member.spend_limit >= total and member.duty in ("APPROVER", "ADMIN"):
        needs_approval = False

    rev_hash = _hash_po(body.po_number.strip(), computed_lines, total)
    po = PurchaseOrder(
        account_id=acc.id, outlet_id=outlet.id, po_number=body.po_number.strip(), requester_ref=req_ref,
        approver_ref=None if needs_approval else req_ref, currency=acc.currency, total_amount=total,
        revision_hash=rev_hash, lines=computed_lines,
        state="PENDING_APPROVAL" if needs_approval else "APPROVED",
        approved_at=None if needs_approval else clock.now(), notes=body.notes,
    )
    db.add(po)
    await db.flush()
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="CREATE", entity_type="PurchaseOrder", entity_id=str(po.id), shop_id=acc.shop_id)
    await db.commit()
    return ok({
        "id": str(po.id), "po_number": po.po_number, "state": po.state, "needs_approval": needs_approval,
        "total_amount": show(po.total_amount, po.currency), "currency": po.currency, "revision_hash": po.revision_hash, "lines": po.lines,
    })


@router.post("/business/purchase-orders/{po_id}/approve")
async def approve_po(po_id: uuid.UUID, body: PoApproveIn, user: CurrentUser = Depends(require_permission("b2b", "approve")), db: AsyncSession = Depends(get_db)):
    """API-057: Independent approver validates revision hash and atomically locks trade credit (FR-051, FR-052, BR-08A)."""
    po = await lock(db, PurchaseOrder, po_id, "PurchaseOrder")
    await _account(db, user, po.account_id, "approve", po.outlet_id, "PurchaseOrder")
    if po.state != "PENDING_APPROVAL":
        raise conflict("PO_NOT_PENDING", f"Purchase order is already {po.state}")
    approver_ref = body.approver_ref or f"user:{user.id}"
    if approver_ref == po.requester_ref:
        raise forbidden("Approving a purchase order above personal ceiling requires a different authorized approver")
    if body.revision_hash != po.revision_hash:
        raise conflict("REVISION_MISMATCH", "Purchase order revision hash does not match current scope")

    # Lock business account and serialize credit limit (FR-052, BR-08A)
    acc = await lock(db, BusinessAccount, po.account_id, "BusinessAccount")
    if acc.credit_used + po.total_amount > acc.credit_limit:
        raise conflict("CREDIT_LIMIT_EXCEEDED", f"Available credit {show(acc.credit_limit - acc.credit_used, acc.currency)} {acc.currency} is insufficient for {show(po.total_amount, acc.currency)} {acc.currency}")

    acc.credit_used += po.total_amount
    acc.version += 1
    po.approver_ref = approver_ref
    po.state = "APPROVED"
    po.approved_at = clock.now()
    po.version += 1
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="APPROVE", entity_type="PurchaseOrder", entity_id=str(po.id), shop_id=acc.shop_id)
    await db.commit()
    return ok({
        "id": str(po.id), "state": po.state, "approver_ref": po.approver_ref,
        "credit_used": show(acc.credit_used, acc.currency), "credit_available": show(acc.credit_limit - acc.credit_used, acc.currency),
    })


@router.post("/business/purchase-orders/{po_id}/fulfill")
async def fulfill_po(po_id: uuid.UUID, user: CurrentUser = Depends(require_permission("b2b", "update")), db: AsyncSession = Depends(get_db)):
    """FR-131: Convert approved business commitment to Receivable without double counting credit."""
    po = await lock(db, PurchaseOrder, po_id, "PurchaseOrder")
    await _account(db, user, po.account_id, "update", po.outlet_id, "PurchaseOrder")
    if po.state != "APPROVED":
        raise conflict("PO_NOT_APPROVED", "Only APPROVED purchase orders can be fulfilled into receivables")
    acc = await lock(db, BusinessAccount, po.account_id, "BusinessAccount")
    now = clock.now()
    inv_no = await next_daily_number(db, f"B2B-{acc.id.hex[:12]}", f"INV-B2B-{acc.id.hex[:8].upper()}", "Asia/Phnom_Penh")
    rec = Receivable(
        account_id=acc.id, order_id=po.order_id, invoice_no=inv_no, currency=po.currency,
        original_amount=po.total_amount, paid_amount=Decimal(0), issued_at=now,
        due_date=now + timedelta(days=acc.terms_days), state="OPEN",
    )
    db.add(rec)
    po.state = "COMMITTED"
    po.version += 1
    await db.flush()
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="FULFILL", entity_type="Receivable", entity_id=str(rec.id), shop_id=acc.shop_id)
    await db.commit()
    return ok({
        "receivable_id": str(rec.id), "invoice_no": rec.invoice_no, "original_amount": show(rec.original_amount, rec.currency),
        "remaining": show(rec.original_amount - rec.paid_amount, rec.currency), "due_date": rec.due_date.isoformat(),
        "credit_used": show(acc.credit_used, acc.currency),
    })


@router.get("/receivables")
async def list_receivables(account_id: Optional[uuid.UUID] = None, user: CurrentUser = Depends(require_permission("b2b", "view")), db: AsyncSession = Depends(get_db)):
    mine = user.record_filter(BusinessAccount.shop_id, None, "b2b")
    stmt = select(Receivable).join(BusinessAccount, BusinessAccount.id == Receivable.account_id).where(mine).order_by(Receivable.issued_at.desc())
    if account_id:
        stmt = stmt.where(Receivable.account_id == account_id)
    rows = (await db.execute(stmt.limit(100))).scalars().all()
    return ok([
        {
            "id": str(r.id), "account_id": str(r.account_id), "invoice_no": r.invoice_no, "currency": r.currency,
            "original_amount": show(r.original_amount, r.currency), "paid_amount": show(r.paid_amount, r.currency),
            "remaining": show(r.original_amount - r.paid_amount, r.currency), "due_date": r.due_date.isoformat(), "state": r.state,
        }
        for r in rows
    ])


@router.post("/receivables/{receivable_id}/allocations", status_code=201)
async def allocate_receivable(receivable_id: uuid.UUID, body: AllocationIn, user: CurrentUser = Depends(require_permission("b2b", "approve")), db: AsyncSession = Depends(get_db)):
    """API-058 / FR-132: Allocate partial or full company receipt to a receivable and release trade credit."""
    rec = await lock(db, Receivable, receivable_id, "Receivable")
    await _account(db, user, rec.account_id, "approve", what="Receivable")
    remaining = rec.original_amount - rec.paid_amount
    if body.amount > remaining:
        raise conflict("ALLOCATION_EXCEEDS_DUE", f"Allocation {body.amount} exceeds remaining receivable {remaining}")
    acc = await lock(db, BusinessAccount, rec.account_id, "BusinessAccount")
    alloc = ReceivableAllocation(
        receivable_id=rec.id, account_id=acc.id, receipt_ref=body.receipt_ref.strip(),
        amount=body.amount, currency=rec.currency, allocated_by=user.id, allocated_at=clock.now(),
    )
    db.add(alloc)
    rec.paid_amount += body.amount
    rec.state = "PAID" if rec.paid_amount >= rec.original_amount else "PARTIAL"
    rec.version += 1
    acc.credit_used = max(Decimal(0), acc.credit_used - body.amount)
    acc.version += 1
    await db.flush()
    await record_audit_log(db, user_id=user.id, role_code=user.role_code, action="ALLOCATE", entity_type="Receivable", entity_id=str(rec.id), shop_id=acc.shop_id)
    await db.commit()
    return ok({
        "allocation_id": str(alloc.id), "receivable_id": str(rec.id), "state": rec.state,
        "paid_amount": show(rec.paid_amount, rec.currency), "remaining": show(rec.original_amount - rec.paid_amount, rec.currency),
        "credit_available": show(acc.credit_limit - acc.credit_used, acc.currency),
    })


@router.get("/business/accounts/{account_id}/statement")
async def get_statement(
    account_id: uuid.UUID,
    period_from: Optional[datetime] = None,
    period_to: Optional[datetime] = None,
    user: CurrentUser = Depends(require_permission("b2b", "view")),
    db: AsyncSession = Depends(get_db),
):
    """API-059 / FR-132: Statement by period (opening + billed - paid = closing)."""
    acc = await _account(db, user, account_id, "view")
    now = clock.now()
    p_from = period_from or (now - timedelta(days=30))
    p_to = period_to or (now + timedelta(seconds=1))

    # Opening balance = receivables issued before p_from minus allocations before p_from
    open_billed = (await db.execute(select(func.coalesce(func.sum(Receivable.original_amount), 0)).where(Receivable.account_id == account_id, Receivable.issued_at < p_from))).scalar() or Decimal(0)
    open_paid = (await db.execute(select(func.coalesce(func.sum(ReceivableAllocation.amount), 0)).where(ReceivableAllocation.account_id == account_id, ReceivableAllocation.allocated_at < p_from))).scalar() or Decimal(0)
    opening = Decimal(str(open_billed)) - Decimal(str(open_paid))

    recs = (await db.execute(select(Receivable).where(Receivable.account_id == account_id, Receivable.issued_at >= p_from, Receivable.issued_at <= p_to).order_by(Receivable.issued_at))).scalars().all()
    allocs = (await db.execute(select(ReceivableAllocation).where(ReceivableAllocation.account_id == account_id, ReceivableAllocation.allocated_at >= p_from, ReceivableAllocation.allocated_at <= p_to).order_by(ReceivableAllocation.allocated_at))).scalars().all()

    billed = sum((r.original_amount for r in recs), Decimal(0))
    paid = sum((a.amount for a in allocs), Decimal(0))
    closing = opening + billed - paid

    lines = [
        {"date": r.issued_at.isoformat(), "type": "INVOICE", "ref": r.invoice_no, "debit": show(r.original_amount, acc.currency), "credit": show(Decimal(0), acc.currency)}
        for r in recs
    ] + [
        {"date": a.allocated_at.isoformat(), "type": "RECEIPT", "ref": a.receipt_ref, "debit": show(Decimal(0), acc.currency), "credit": show(a.amount, acc.currency)}
        for a in allocs
    ]
    lines.sort(key=lambda x: x["date"])

    return ok({
        "account_id": str(acc.id), "company_name": acc.company_name, "currency": acc.currency,
        "period_from": p_from.isoformat(), "period_to": p_to.isoformat(),
        "opening_balance": show(opening, acc.currency), "billed_total": show(billed, acc.currency),
        "paid_total": show(paid, acc.currency), "closing_balance": show(closing, acc.currency),
        "lines": lines,
    })
