"""Scheduled promotions & combo bundle deals API."""
from decimal import Decimal
from typing import List, Optional
import uuid
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import not_found
from app.models.merchant import Shop
from app.models.promotions import ComboBundle
from app.schemas.common import ok
from app.services import clock
from app.services.pricing import show

router = APIRouter(prefix="/promotions", tags=["Promotions & Bundles"])

DAY_MAP = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def is_bundle_active_now(b: ComboBundle) -> bool:
    if not b.active:
        return False
    local_now = clock.now().astimezone(ZoneInfo("Asia/Phnom_Penh"))
    day = DAY_MAP[local_now.weekday()]
    days = [d.lower() for d in (b.days_of_week or DAY_MAP)]
    return day in days and b.start_hour <= local_now.hour < b.end_hour


def _out(b: ComboBundle) -> dict:
    savings = max(Decimal(0), b.regular_price - b.bundle_price)
    return {
        "id": str(b.id),
        "shop_id": str(b.shop_id),
        "code": b.code,
        "title_en": b.title_en,
        "title_km": b.title_km,
        "items_summary": b.items_summary,
        "bundle_price": show(b.bundle_price, b.currency),
        "regular_price": show(b.regular_price, b.currency),
        "savings": show(savings, b.currency),
        "currency": b.currency,
        "days_of_week": b.days_of_week,
        "start_hour": b.start_hour,
        "end_hour": b.end_hour,
        "active": b.active,
        "active_now": is_bundle_active_now(b),
    }


class BundleIn(BaseModel):
    shop_id: uuid.UUID
    code: str = Field(min_length=2, max_length=40)
    title_en: str = Field(min_length=2, max_length=120)
    title_km: str = ""
    items_summary: str = ""
    bundle_price: Decimal = Field(gt=0)
    regular_price: Decimal = Field(gt=0)
    currency: str = "KHR"
    days_of_week: List[str] = Field(default_factory=lambda: ["mon", "tue", "wed", "thu", "fri", "sat", "sun"])
    start_hour: int = Field(default=0, ge=0, le=23)
    end_hour: int = Field(default=24, ge=1, le=24)


@router.get("/bundles")
async def list_bundles(user: CurrentUser = Depends(require_permission("loyalty", "view")), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(ComboBundle).where(user.shop_filter(ComboBundle.shop_id, "loyalty")).order_by(ComboBundle.created_at.desc()).limit(100))).scalars().all()
    return ok([_out(b) for b in rows])


@router.post("/bundles", status_code=201)
async def create_bundle(body: BundleIn, user: CurrentUser = Depends(require_permission("loyalty", "create")), db: AsyncSession = Depends(get_db)):
    shop = await db.get(Shop, body.shop_id)
    if not shop:
        raise not_found("Shop")
    user.require(shop.id, None, "loyalty", "create", "Shop")
    b = ComboBundle(
        shop_id=shop.id,
        code=body.code.strip().upper(),
        title_en=body.title_en.strip(),
        title_km=body.title_km.strip(),
        items_summary=body.items_summary.strip(),
        bundle_price=body.bundle_price,
        regular_price=body.regular_price,
        currency=body.currency.upper(),
        days_of_week=[d.lower() for d in body.days_of_week],
        start_hour=body.start_hour,
        end_hour=body.end_hour,
        active=True,
    )
    db.add(b)
    await db.flush()
    await db.commit()
    return ok(_out(b))


@router.patch("/bundles/{bundle_id}/toggle")
async def toggle_bundle(bundle_id: uuid.UUID, user: CurrentUser = Depends(require_permission("loyalty", "update")), db: AsyncSession = Depends(get_db)):
    b = await db.get(ComboBundle, bundle_id)
    if not b:
        raise not_found("ComboBundle")
    user.require(b.shop_id, None, "loyalty", "update", "ComboBundle")
    b.active = not b.active
    await db.commit()
    return ok(_out(b))
