"""Transaction helpers: write lock, row lock, idempotent operations, audit, numbering."""
from datetime import timedelta
import json
from typing import Any, Awaitable, Callable, Optional
import uuid
from fastapi import Request
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import CurrentUser, get_client_ip
from app.core.exceptions import bad_request, conflict, not_found
from app.models.auth import DocumentSequence, Notification
from app.models.identity import Grant
from app.models.selling import OperationKey
from app.services import clock, vault
from app.services.common import _json_safe, record_audit_log


async def write_lock(db: AsyncSession) -> None:
    """Start a serialised write on SQLite, which has no row locks. PostgreSQL relies on SELECT ... FOR UPDATE."""
    if db.bind.dialect.name != "sqlite":
        return
    raw = await (await db.connection()).get_raw_connection()
    if not raw.driver_connection.in_transaction:
        await db.execute(text("BEGIN IMMEDIATE"))


async def lock(db: AsyncSession, model, row_id: uuid.UUID, what: str = "Record", options: tuple = ()):
    """Lock one row and re-read it, so checks run against committed state and not an earlier snapshot."""
    await write_lock(db)
    stmt = select(model).options(*options).where(model.id == row_id).with_for_update(of=model).execution_options(populate_existing=True)
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        raise not_found(what)
    return row


def check_version(row, version: Optional[int]) -> None:
    if version is not None and row.version != version:
        raise conflict("STALE_VERSION", "This record changed since you opened it. Refresh and try again.",
                       "ទិន្នន័យនេះត្រូវបានកែប្រែ។ សូមផ្ទុកឡើងវិញ។", {"current": row.version})


async def once(
    db: AsyncSession, principal: str, scope: str, key: Optional[str], body: Any, work: Callable[[], Awaitable[dict]]
) -> dict:
    """Run `work` at most once per (principal, scope, key) and commit it together with its stored result.

    A repeat with the same body returns the first result with `replay: true`; a different body is a 409 (FR-048).
    """
    if not key or len(key) < 8:
        raise bad_request("IDEMPOTENCY_KEY_REQUIRED", "Send an Idempotency-Key header of at least 8 characters")
    key_hash = vault.digest(key)
    request_hash = vault.digest(json.dumps(_json_safe(body), sort_keys=True, default=str))
    find = select(OperationKey).where(
        OperationKey.principal_ref == principal, OperationKey.scope == scope, OperationKey.key_hash == key_hash
    )
    await write_lock(db)
    row = (await db.execute(find)).scalar_one_or_none()
    if row is None:
        row = OperationKey(principal_ref=principal, scope=scope, key_hash=key_hash, request_hash=request_hash, expires_at=clock.now() + timedelta(days=2))
        try:
            async with db.begin_nested():
                db.add(row)
                await db.flush()
        except IntegrityError:  # a parallel request with this key committed first
            row = (await db.execute(find)).scalar_one()
        else:
            result = _json_safe(await work())
            row.result = result
            await db.commit()
            return {**result, "replay": False}
    if row.request_hash != request_hash:
        raise conflict("KEY_CONFLICT", "This operation key was already used for a different request", "លេខប្រតិបត្តិការនេះត្រូវបានប្រើរួចហើយ")
    return {**(row.result or {}), "replay": True}


async def next_daily_number(db: AsyncSession, scope: str, prefix: str, tz: str, pad: int = 6) -> str:
    """PP01-ORD-20261214-000017: gap-free per scope and local day."""
    day = clock.local(clock.now(), tz).strftime("%Y%m%d")
    find = (
        select(DocumentSequence)
        .where(DocumentSequence.doc_type == scope, DocumentSequence.year == int(day))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    seq = (await db.execute(find)).scalar_one_or_none()
    if seq is None:
        try:
            async with db.begin_nested():
                db.add(DocumentSequence(doc_type=scope, year=int(day), last_number=0))
                await db.flush()
        except IntegrityError:
            pass
        seq = (await db.execute(find)).scalar_one()
    seq.last_number += 1
    await db.flush()
    return f"{prefix}-{day}-{seq.last_number:0{pad}d}"


async def audit(
    db: AsyncSession, request: Optional[Request], user: CurrentUser, action: str, entity: str, entity_id: Any,
    shop_id: Optional[uuid.UUID] = None, old: Optional[dict] = None, new: Optional[dict] = None, reason: Optional[str] = None,
) -> None:
    await record_audit_log(
        db, user_id=user.id, role_code=user.role_code, client_ip=get_client_ip(request) if request else None,
        endpoint=str(request.url.path)[:200] if request else None, action=action, entity_type=entity, entity_id=str(entity_id),
        old_values=old, new_values=new, reason=reason, shop_id=shop_id,
    )


async def notify(
    db: AsyncSession, shop_id: uuid.UUID, outlet_id: uuid.UUID, roles: tuple[str, ...], title: str, message: str,
    href: str, severity: str = "INFO",
) -> None:
    """In-app notice to people who hold one of these duties at this outlet right now."""
    now = clock.now()
    rows = (await db.execute(select(Grant).where(Grant.shop_id == shop_id, Grant.role.in_(roles), Grant.revoked_at.is_(None)))).scalars().all()
    users = {
        g.user_id for g in rows
        if g.outlet_id in (None, outlet_id) and g.start_at <= now and (g.end_at is None or g.end_at > now)
    }
    for uid in users:
        db.add(Notification(user_id=uid, severity=severity, title=title, message=message, href=href))
