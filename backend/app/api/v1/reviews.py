"""Verified customer ratings and reviews API."""
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import Buyer, CurrentUser, get_buyer, require_permission
from app.core.exceptions import conflict, not_found, unauthorized
from app.models.merchant import Shop
from app.models.orders import Order
from app.models.reviews import ShopReview
from app.schemas.common import ok
from app.services import clock

router = APIRouter(prefix="/reviews", tags=["Reviews & Ratings"])


FINISHED = ("HANDED_OFF", "COMPLETED")


class ReviewIn(BaseModel):
    shop_id: uuid.UUID
    order_id: Optional[uuid.UUID] = None
    buyer_name: str = Field(default="Customer", min_length=1, max_length=80)
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=600)


class ReplyIn(BaseModel):
    reply_text: str = Field(min_length=2, max_length=600)


@router.get("")
async def list_reviews(shop_id: uuid.UUID = Query(...), db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(select(ShopReview).where(ShopReview.shop_id == shop_id).order_by(ShopReview.created_at.desc()).limit(50))
    ).scalars().all()
    avg = round(sum(r.rating for r in rows) / len(rows), 2) if rows else 0.0
    return ok({
        "shop_id": str(shop_id),
        "rating_avg": avg,
        "review_count": len(rows),
        "reviews": [
            {
                "id": str(r.id),
                "buyer_name": r.buyer_name,
                "rating": r.rating,
                "comment": r.comment,
                "verified_purchase": r.verified_purchase,
                "reply_text": r.reply_text,
                "replied_at": r.replied_at.isoformat() if r.replied_at else None,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    })


@router.post("", status_code=201)
async def create_review(body: ReviewIn, buyer: Buyer = Depends(get_buyer), db: AsyncSession = Depends(get_db)):
    """Only somebody who bought here or verified an account may review. The purchase mark comes from the session's own finished order."""
    shop = await db.get(Shop, body.shop_id)
    if not shop:
        raise not_found("Shop")

    if body.order_id:
        order = await db.get(Order, body.order_id)
        if not order or order.shop_id != shop.id or order.buyer_ref not in buyer.refs:
            raise not_found("Order")
        if order.fulfillment not in FINISHED:
            raise conflict("ORDER_NOT_FINISHED", "You can review this order after you receive it")
        existing = (await db.execute(select(ShopReview).where(ShopReview.order_id == order.id))).scalar_one_or_none()
        if existing:
            raise conflict("REVIEW_ALREADY_EXISTS", "This order has already been reviewed")
    else:  # the shop page does not name an order: use the newest finished one that has no review yet
        order = (
            await db.execute(
                select(Order)
                .where(Order.shop_id == shop.id, Order.buyer_ref.in_(buyer.refs), Order.fulfillment.in_(FINISHED))
                .where(~select(ShopReview.id).where(ShopReview.order_id == Order.id).exists())
                .order_by(Order.placed_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
    if order is None and buyer.identity is None:
        raise unauthorized("VERIFICATION_REQUIRED", "Verify your phone or buy from this shop before writing a review")

    rev = ShopReview(
        shop_id=shop.id,
        order_id=order.id if order else None,
        buyer_ref=buyer.ref,
        buyer_name=body.buyer_name.strip() or "Customer",
        rating=body.rating,
        comment=body.comment.strip(),
        verified_purchase=order is not None,
    )
    db.add(rev)
    await db.flush()
    await db.commit()
    return ok({
        "id": str(rev.id),
        "shop_id": str(rev.shop_id),
        "rating": rev.rating,
        "comment": rev.comment,
        "verified_purchase": rev.verified_purchase,
    })


@router.post("/{review_id}/reply")
async def reply_review(review_id: uuid.UUID, body: ReplyIn, user: CurrentUser = Depends(require_permission("shops", "update")), db: AsyncSession = Depends(get_db)):
    rev = await db.get(ShopReview, review_id)
    if not rev:
        raise not_found("ShopReview")
    user.require(rev.shop_id, None, "shops", "update", "ShopReview")
    rev.reply_text = body.reply_text.strip()
    rev.replied_at = clock.now()
    await db.commit()
    return ok({"id": str(rev.id), "reply_text": rev.reply_text, "replied_at": rev.replied_at.isoformat()})
