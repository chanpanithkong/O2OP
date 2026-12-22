"""Customer Self-Service Portal API for frontend-web (/account): orders, loyalty wallets, receipt claims & saved addresses."""
from decimal import Decimal
from typing import Optional
import uuid
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import Buyer, get_buyer
from app.core.exceptions import not_found
from app.models.delivery import DeliveryAddress
from app.models.loyalty import LoyaltyWallet, PointEvent
from app.models.merchant import Shop
from app.models.orders import Order
from app.schemas.common import ok
from app.services import clock, vault
from app.services.pricing import show

router = APIRouter(prefix="/customer", tags=["Customer Portal"])


class SaveAddressIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    landmark: str = Field(min_length=2, max_length=200)
    contact_phone: Optional[str] = None


@router.get("/overview")
async def customer_overview(buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    """The caller's own order history, point wallets, recent point events and saved addresses. The session decides whose they are."""
    orders = (
        await db.execute(select(Order).options(selectinload(Order.lines)).where(Order.buyer_ref.in_(buyer.refs)).order_by(Order.placed_at.desc()).limit(30))
    ).scalars().all()

    shop_ids = list({o.shop_id for o in orders})
    wallets = (
        await db.execute(select(LoyaltyWallet).where(LoyaltyWallet.buyer_ref.in_(buyer.refs)).order_by(LoyaltyWallet.created_at.desc()))
    ).scalars().all()
    shop_ids = list(set(shop_ids) | {w.shop_id for w in wallets})

    shops = (await db.execute(select(Shop).where(Shop.id.in_(shop_ids)))).scalars().all() if shop_ids else []
    shop_map = {s.id: s for s in shops}

    wallet_ids = [w.id for w in wallets]
    point_events = (
        await db.execute(select(PointEvent).where(PointEvent.wallet_id.in_(wallet_ids)).order_by(PointEvent.created_at.desc()).limit(25))
    ).scalars().all() if wallet_ids else []

    addresses = (
        await db.execute(select(DeliveryAddress).where(DeliveryAddress.buyer_ref.in_(buyer.refs)).order_by(DeliveryAddress.created_at.desc()).limit(20))
    ).scalars().all()

    return ok({
        "verified": buyer.identity is not None,
        "orders": [
            {
                "id": str(o.id),
                "public_no": o.public_no,
                "shop_slug": shop_map[o.shop_id].slug if o.shop_id in shop_map else "",
                "shop_name_en": shop_map[o.shop_id].name_en if o.shop_id in shop_map else "",
                "shop_name_km": shop_map[o.shop_id].name_km if o.shop_id in shop_map else "",
                "mode": o.mode,
                "fulfillment": o.fulfillment,
                "pay_state": o.pay_state,
                "total": show(o.total, o.currency),
                "currency": o.currency,
                "placed_at": o.placed_at.isoformat(),
                "item_count": len(o.lines),
            }
            for o in orders
        ],
        "wallets": [
            {
                "id": str(w.id),
                "shop_id": str(w.shop_id),
                "shop_name_en": shop_map[w.shop_id].name_en if w.shop_id in shop_map else "",
                "shop_name_km": shop_map[w.shop_id].name_km if w.shop_id in shop_map else "",
                "available": w.available,
                "held": w.held,
                "debt": w.debt,
            }
            for w in wallets
        ],
        "point_events": [
            {
                "id": str(pe.id),
                "delta": pe.delta,
                "reason": pe.reason,
                "created_at": pe.created_at.isoformat(),
            }
            for pe in point_events
        ],
        "addresses": [
            {
                "id": str(a.id),
                "latitude": float(a.latitude),
                "longitude": float(a.longitude),
                "landmark": a.landmark or "",
                "address_rev": a.address_rev,
            }
            for a in addresses
        ],
    })


@router.post("/addresses", status_code=201)
async def save_customer_address(body: SaveAddressIn, buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    """Save a reusable delivery pin and landmark for a customer."""
    addr = DeliveryAddress(
        buyer_ref=buyer.ref,
        latitude=Decimal(str(round(body.latitude, 6))),
        longitude=Decimal(str(round(body.longitude, 6))),
        landmark=body.landmark.strip(),
        contact_cipher=vault.encrypt(body.contact_phone.strip()) if body.contact_phone else "",
        consent_at=clock.now(),
        address_rev=1,
    )
    db.add(addr)
    await db.flush()
    await db.commit()
    return ok({
        "id": str(addr.id),
        "latitude": float(addr.latitude),
        "longitude": float(addr.longitude),
        "landmark": addr.landmark,
    })


@router.delete("/addresses/{address_id}")
async def delete_customer_address(address_id: uuid.UUID, buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    """Delete a customer's own saved delivery address."""
    addr = await db.get(DeliveryAddress, address_id)
    if not addr or addr.buyer_ref not in buyer.refs:
        raise not_found("DeliveryAddress")
    await db.delete(addr)
    await db.commit()
    return ok({"deleted": True, "id": str(address_id)})
