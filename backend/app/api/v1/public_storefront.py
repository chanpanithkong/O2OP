"""Zero-PII database-driven public storefront aggregation for frontend-web (GET /api/v1/public/storefront)."""
from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.auth import SystemSetting
from app.models.catalog import Price, Product, Sku
from app.models.delivery import DeliveryZone
from app.models.loyalty import Voucher
from app.models.merchant import Outlet, Shop
from app.models.orders import Order, OrderLine
from app.models.promotions import ComboBundle
from app.models.reviews import ShopReview
from app.api.v1.promotions import is_bundle_active_now
from app.schemas.common import ok
from app.services import clock
from app.services.pricing import show

router = APIRouter(prefix="/public", tags=["Public Storefront"])


@router.get("/storefront")
async def public_storefront(
    q: Optional[str] = Query(default=None),
    khan: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Aggregate live published shops, branches, trending products, active vouchers, and operator contact (zero PII)."""
    now = clock.now()
    shops = (await db.execute(select(Shop).where(Shop.publication == "PUBLISHED").order_by(Shop.name_en))).scalars().all()
    shop_ids = [s.id for s in shops]

    outlets = (await db.execute(select(Outlet).where(Outlet.shop_id.in_(shop_ids), Outlet.paused == False).order_by(Outlet.code))).scalars().all() if shop_ids else []  # noqa: E712
    zones_by_outlet = {}
    if outlets:
        zrows = (await db.execute(select(DeliveryZone).where(DeliveryZone.outlet_id.in_([o.id for o in outlets]), DeliveryZone.active == True))).scalars().all()  # noqa: E712
        for z in zrows:
            zones_by_outlet.setdefault(str(z.outlet_id), []).append({
                "code": z.code, "name_en": z.name_en, "name_km": z.name_km, "fee": show(z.fee, z.currency), "currency": z.currency,
            })

    # Rank trending SKUs by confirmed order volume
    demand_rows = (await db.execute(
        select(OrderLine.sku_id, func.coalesce(func.sum(OrderLine.ordered), 0).label("qty"))
        .join(Order, Order.id == OrderLine.order_id)
        .where(Order.fulfillment.notin_(("CANCELLED", "REJECTED", "EXPIRED")))
        .group_by(OrderLine.sku_id)
        .order_by(func.sum(OrderLine.ordered).desc())
        .limit(12)
    )).all()
    demand_map = {str(r[0]): int(r[1]) for r in demand_rows}

    products = (await db.execute(
        select(Product).where(Product.shop_id.in_(shop_ids), Product.visibility == "VISIBLE", Product.pharmacy_review != "PENDING").limit(24)
    )).scalars().all() if shop_ids else []

    skus = (await db.execute(select(Sku).where(Sku.product_id.in_([p.id for p in products]), Sku.sellable == True))).scalars().all() if products else []  # noqa: E712
    prices = (await db.execute(select(Price).where(Price.sku_id.in_([s.id for s in skus])))).scalars().all() if skus else []
    price_by_sku = {}
    for pr in prices:
        price_by_sku.setdefault(str(pr.sku_id), pr)

    sku_by_product = {}
    for sk in skus:
        sku_by_product.setdefault(str(sk.product_id), []).append(sk)

    shop_by_id = {str(s.id): s for s in shops}
    trending = []
    for p in products:
        p_skus = sku_by_product.get(str(p.id), [])
        if not p_skus:
            continue
        first_sku = p_skus[0]
        pr = price_by_sku.get(str(first_sku.id))
        sh = shop_by_id.get(str(p.shop_id))
        trending.append({
            "product_id": str(p.id), "sku_id": str(first_sku.id), "sku_code": first_sku.code,
            "shop_slug": sh.slug if sh else "", "shop_name_en": sh.name_en if sh else "", "shop_name_km": sh.name_km if sh else "",
            "title_en": p.title_en, "title_km": p.title_km, "category": p.category,
            "description_en": p.description_en, "description_km": p.description_km,
            "price": show(pr.amount, pr.currency) if pr else "0", "currency": pr.currency if pr else "KHR",
            "orders_count": sum(demand_map.get(str(s.id), 0) for s in p_skus),
        })
    trending.sort(key=lambda x: (-x["orders_count"], x["title_en"]))

    vouchers = (await db.execute(
        select(Voucher).where(Voucher.shop_id.in_(shop_ids), Voucher.active == True, Voucher.ends_at >= now).limit(10)  # noqa: E712
    )).scalars().all() if shop_ids else []

    bundles = (await db.execute(
        select(ComboBundle).where(ComboBundle.shop_id.in_(shop_ids), ComboBundle.active == True).limit(10)  # noqa: E712
    )).scalars().all() if shop_ids else []

    rev_stats = (
        await db.execute(select(ShopReview.shop_id, func.avg(ShopReview.rating), func.count(ShopReview.id)).group_by(ShopReview.shop_id))
    ).all() if shop_ids else []
    rating_map = {str(r[0]): (round(float(r[1]), 1), int(r[2])) for r in rev_stats}

    all_khans = sorted({o.khan for o in outlets if o.khan})
    all_categories = sorted({p.category for p in products if p.category})
    ql = (q or "").strip().lower()
    kl = (khan or "").strip().lower()
    cl = (category or "").strip().lower()

    if cl:
        trending = [t for t in trending if t["category"].lower() == cl]
    if ql:
        trending = [t for t in trending if ql in t["title_en"].lower() or ql in t["title_km"].lower() or ql in t["shop_name_en"].lower()]

    sys_setting = (await db.execute(select(SystemSetting).limit(1))).scalar_one_or_none()
    shop_items = []
    for s in shops:
        s_outlets = [o for o in outlets if o.shop_id == s.id]
        if kl and not any((o.khan or "").lower() == kl for o in s_outlets):
            continue
        if ql and ql not in s.name_en.lower() and ql not in s.name_km.lower() and not any(ql in (o.khan or "").lower() or ql in o.name_en.lower() for o in s_outlets):
            continue
        r_avg, r_cnt = rating_map.get(str(s.id), (0.0, 0))
        shop_items.append({
            "id": str(s.id), "slug": s.slug, "name_en": s.name_en, "name_km": s.name_km,
            "telegram_ref": s.telegram_ref, "theme": s.theme,
            "rating_avg": r_avg, "review_count": r_cnt,
            "outlets": [
                {
                    "id": str(o.id), "code": o.code, "name_en": o.name_en, "name_km": o.name_km,
                    "province": o.province, "khan": o.khan, "sangkat": o.sangkat,
                    "modes": o.modes, "currency": o.currency, "zones": zones_by_outlet.get(str(o.id), []),
                }
                for o in s_outlets
            ],
        })

    return ok({
        "operator": {
            "name_en": sys_setting.org_name_en if sys_setting else "KampuShop O2O",
            "name_km": sys_setting.org_name_km if sys_setting else "កំពុសប O2O",
            "phone": sys_setting.phone if sys_setting else "+855 23 000 000",
            "email": sys_setting.email if sys_setting else "support@kampushop.kh",
            "address": sys_setting.address if sys_setting else "Phnom Penh, Cambodia",
            "exchange_rate_khr": float(sys_setting.exchange_rate_khr) if sys_setting else 4050.0,
        },
        "filters": {"khans": all_khans, "categories": all_categories},
        "shops": shop_items,
        "trending": trending[:8],
        "offers": [
            {
                "code": v.code, "title_en": v.title_en, "title_km": v.title_km,
                "discount_type": v.discount_type, "discount_value": show(v.discount_value, v.currency),
                "currency": v.currency, "min_order_amount": show(v.min_order_amount, v.currency),
                "exclude_delivery": v.exclude_delivery, "remaining_uses": max(0, v.max_uses - v.used_count - v.held_count),
            }
            for v in vouchers
        ],
        "bundles": [
            {
                "id": str(b.id), "code": b.code, "shop_slug": shop_by_id[str(b.shop_id)].slug if str(b.shop_id) in shop_by_id else "",
                "title_en": b.title_en, "title_km": b.title_km, "items_summary": b.items_summary,
                "bundle_price": show(b.bundle_price, b.currency), "regular_price": show(b.regular_price, b.currency),
                "savings": show(max(Decimal(0), b.regular_price - b.bundle_price), b.currency),
                "currency": b.currency, "start_hour": b.start_hour, "end_hour": b.end_hour,
                "active_now": is_bundle_active_now(b),
            }
            for b in bundles
        ],
    })
