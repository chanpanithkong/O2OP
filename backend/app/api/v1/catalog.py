"""M03: products, variants, options, recipes, prices, per-branch listing switches and reviewed imports."""
import asyncio
from datetime import datetime
from decimal import Decimal, InvalidOperation
import hashlib
import io
import re
from typing import Any, Dict, List, Literal, Optional
import uuid
from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.merchants import outlet_for, shop_for
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, not_found, unprocessable
from app.models.auth import TaxCode
from app.models.catalog import Component, Listing, Modifier, Price, Product, Sku
from app.models.merchant import CatalogImport, Merchant, Outlet
from app.schemas.common import ok
from app.services import clock, stock
from app.services.common import paginate
from app.services.pricing import current_prices, num, show, valid_amount
from app.services.storage_service import load_object, store_object
from app.services.tx import audit, check_version, lock, write_lock

router = APIRouter(tags=["Catalog"])
UNITS = ("EA", "CUP", "BOX", "PACK", "CASE", "BOTTLE", "G", "ML", "KG", "L")
HHMM = r"^([01]\d|2[0-3]):[0-5]\d$|^24:00$"
MAX_IMAGE = 8 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 40_000_000


class SkuIn(BaseModel):
    code: str = Field(..., min_length=1, max_length=40, pattern=r"^[A-Za-z0-9._-]+$")
    barcode: Optional[str] = Field(default=None, max_length=40, pattern=r"^[0-9A-Za-z-]+$")
    attributes: Dict[str, str] = Field(default_factory=dict)
    unit: Literal["EA", "CUP", "BOX", "PACK", "CASE", "BOTTLE", "G", "ML", "KG", "L"] = "EA"
    tracking: Literal["STOCK", "RECIPE", "NONE"] = "STOCK"
    sellable: bool = True


class ProductIn(BaseModel):
    shop_id: uuid.UUID
    title_km: str = Field(..., min_length=1, max_length=200)
    title_en: str = Field(..., min_length=1, max_length=200)
    description_km: str = Field(default="", max_length=1000)
    description_en: str = Field(default="", max_length=1000)
    category: str = Field(..., min_length=1, max_length=80)
    synonyms: List[str] = Field(default_factory=list, max_length=20)
    visibility: Literal["DRAFT", "VISIBLE", "HIDDEN"] = "VISIBLE"
    available_from: Optional[str] = Field(default=None, pattern=HHMM)
    available_to: Optional[str] = Field(default=None, pattern=HHMM)
    skus: List[SkuIn] = Field(default_factory=list, max_length=50)


class ProductPatch(BaseModel):
    version: int
    title_km: Optional[str] = Field(default=None, min_length=1, max_length=200)
    title_en: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description_km: Optional[str] = Field(default=None, max_length=1000)
    description_en: Optional[str] = Field(default=None, max_length=1000)
    category: Optional[str] = Field(default=None, min_length=1, max_length=80)
    synonyms: Optional[List[str]] = None
    visibility: Optional[Literal["DRAFT", "VISIBLE", "HIDDEN", "RETIRED"]] = None
    available_from: Optional[str] = Field(default=None, pattern=HHMM)
    available_to: Optional[str] = Field(default=None, pattern=HHMM)


class SkuPatch(BaseModel):
    version: int
    barcode: Optional[str] = Field(default=None, max_length=40, pattern=r"^[0-9A-Za-z-]+$")
    attributes: Optional[Dict[str, str]] = None
    unit: Optional[Literal["EA", "CUP", "BOX", "PACK", "CASE", "BOTTLE", "G", "ML", "KG", "L"]] = None
    sellable: Optional[bool] = None
    active: Optional[bool] = None


class ChoiceIn(BaseModel):
    code: str = Field(..., pattern=r"^[A-Za-z0-9_-]{1,30}$")
    name_km: str = Field(..., min_length=1, max_length=80)
    name_en: str = Field(..., min_length=1, max_length=80)
    price: Dict[Literal["KHR", "USD"], Decimal] = Field(default_factory=dict)
    active: bool = True


class ModifierIn(BaseModel):
    group_code: str = Field(..., pattern=r"^[A-Za-z0-9_-]{1,30}$")
    name_km: str = Field(default="", max_length=80)
    name_en: str = Field(default="", max_length=80)
    min_count: int = Field(default=0, ge=0, le=20)
    max_count: int = Field(default=1, ge=1, le=20)
    choices: List[ChoiceIn] = Field(..., min_length=1, max_length=40)


class ComponentIn(BaseModel):
    component_sku_id: uuid.UUID
    factor: Decimal = Field(..., gt=0, max_digits=14, decimal_places=6)
    option_ref: Optional[str] = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,30}:[A-Za-z0-9_-]{1,30}$")


class PriceIn(BaseModel):
    outlet_id: uuid.UUID
    sku_id: uuid.UUID
    currency: Literal["KHR", "USD"] = "KHR"
    tier: Literal["RETAIL"] = "RETAIL"
    amount: Decimal = Field(..., ge=0, max_digits=16, decimal_places=2)
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    tax_code: str = Field(default="ZERO", max_length=20)
    replace_current: bool = False  # close the open-ended price at the new start instead of refusing the overlap


class ListingIn(BaseModel):
    suspended: Optional[bool] = None
    hide_low: Optional[bool] = None


class ReviewIn(BaseModel):
    approve: bool
    reason: str = Field(..., min_length=3, max_length=300)


class ImportRow(BaseModel):
    sku: str = Field(default="", max_length=40)
    title_km: str = Field(default="", max_length=200)
    title_en: str = Field(default="", max_length=200)
    category: str = Field(default="", max_length=80)
    unit: str = Field(default="EA", max_length=12)
    price: str = Field(default="", max_length=20)
    skip: bool = False


class RowsIn(BaseModel):
    version: int
    rows: List[ImportRow] = Field(..., max_length=500)


class ParseIn(BaseModel):
    version: int
    text: str = Field(..., min_length=1, max_length=50_000)


class VersionIn(BaseModel):
    version: int


# ------------------------------------------------------------------------------------------------ images
def clean_image(data: bytes) -> bytes:
    """Accept only real JPEG, PNG or WebP up to 8 MB and re-encode, which drops GPS and other metadata (NFR-026)."""
    if len(data) > MAX_IMAGE:
        raise unprocessable("IMAGE_TOO_LARGE", "Photos can be up to 8 MB", "រូបភាពអាចមានទំហំរហូតដល់ 8 MB")
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ("JPEG", "PNG", "WEBP"):
                raise ValueError(im.format)
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1600, 1600))
            out = io.BytesIO()
            im.save(out, "WEBP", quality=82)
            return out.getvalue()
    except (ValueError, OSError, Image.DecompressionBombError):
        raise unprocessable("INVALID_IMAGE", "Upload a JPEG, PNG or WebP photo", "សូមបញ្ចូលរូបភាព JPEG, PNG ឬ WebP")


async def read_image(file: UploadFile) -> bytes:
    return await asyncio.to_thread(clean_image, await file.read(MAX_IMAGE + 1))


@router.get("/media/products/{name}")
async def product_image(name: str):
    """Public product photos only. Import pages have no public address."""
    if not re.match(r"^[0-9a-f]{32}\.webp$", name):
        raise not_found("Image")
    data = await load_object(f"public/products/{name}", "MINIO")
    if data is None:
        raise not_found("Image")
    return Response(data, media_type="image/webp", headers={"Cache-Control": "public, max-age=31536000, immutable"})


# ------------------------------------------------------------------------------------------------ products
def sku_view(s: Sku, price: Optional[Price] = None, a: Optional[stock.Availability] = None, currency: str = "KHR") -> Dict[str, Any]:
    d = {"id": str(s.id), "product_id": str(s.product_id), "code": s.code, "barcode": s.barcode, "attributes": s.attributes, "unit": s.unit, "tracking": s.tracking,
         "sellable": s.sellable, "active": s.active, "version": s.version}
    if a is not None:
        d.update(price=show(price.amount, currency) if price else None, tax_code=price.tax_code if price else None, currency=currency,
                 available=num(a.available) if a.available is not None else None, visible=a.visible, suspended=a.suspended, low=a.low, hide_low=a.hide_low)
    return d


def product_view(p: Product) -> Dict[str, Any]:
    return {"id": str(p.id), "shop_id": str(p.shop_id), "title_km": p.title_km, "title_en": p.title_en, "description_km": p.description_km, "description_en": p.description_en,
            "category": p.category, "synonyms": [x for x in p.synonyms.split("\n") if x], "image_ref": p.image_ref, "visibility": p.visibility, "available_from": p.available_from,
            "available_to": p.available_to, "pharmacy_review": p.pharmacy_review, "version": p.version,
            "modifiers": [{"group_code": m.group_code, "name_km": m.name_km, "name_en": m.name_en, "min_count": m.min_count, "max_count": m.max_count, "choices": m.choices} for m in p.modifiers]}


async def product_for(db: AsyncSession, user: CurrentUser, product_id: uuid.UUID, action: str) -> Product:
    p = (await db.execute(select(Product).options(selectinload(Product.skus), selectinload(Product.modifiers)).where(Product.id == product_id))).scalar_one_or_none()
    if p is None:
        raise not_found("Product")
    user.require(p.shop_id, None if action != "view" else next((d.outlet_id for d in user.duties if d.shop_id == p.shop_id), None), "catalog", action, "Product")
    return p


async def sku_for(db: AsyncSession, user: CurrentUser, sku_id: uuid.UUID, action: str) -> Sku:
    s = (await db.execute(select(Sku).where(Sku.id == sku_id))).scalar_one_or_none()
    if s is None:
        raise not_found("SKU")
    user.require(s.shop_id, None, "catalog", action, "SKU")
    return s


async def add_sku(db: AsyncSession, product: Product, data: SkuIn) -> Sku:
    s = Sku(id=uuid.uuid4(), shop_id=product.shop_id, product_id=product.id, active=True, version=1, **data.model_dump())
    db.add(s)
    try:
        async with db.begin_nested():
            await db.flush()
    except IntegrityError:
        raise conflict("DUPLICATE_SKU", f"SKU or barcode of {data.code} is already in use", "SKU ឬបាកូដនេះមានរួចហើយ", {"sku": data.code})
    if s.tracking == "STOCK":
        for oid in (await db.execute(select(Outlet.id).where(Outlet.shop_id == product.shop_id))).scalars().all():
            await stock.ensure_balance(db, oid, s.id)
    return s


@router.get("/products")
async def list_products(
    outlet_id: uuid.UUID, q: Optional[str] = None, category: Optional[str] = None, visibility: Optional[str] = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("catalog", "view")), db: AsyncSession = Depends(get_db),
):
    """Console list with the chosen branch's price, stock and switches."""
    o = await outlet_for(db, user, outlet_id, "catalog", "view")
    stmt = select(Product).options(selectinload(Product.skus), selectinload(Product.modifiers)).where(Product.shop_id == o.shop_id).order_by(Product.category, Product.title_en, Product.id)
    if category:
        stmt = stmt.where(Product.category == category)
    if visibility:
        stmt = stmt.where(Product.visibility == visibility.upper())
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Product.title_en.ilike(like), Product.title_km.ilike(like), Product.synonyms.ilike(like),
                              Product.id.in_(select(Sku.product_id).where(or_(Sku.code.ilike(like), Sku.barcode == q.strip())))))
    rows, total, page, page_size = await paginate(db, stmt, page, page_size)
    ids = [s.id for p in rows for s in p.skus]
    avail = await stock.availability(db, o.id, ids)
    prices = await current_prices(db, o.id, ids, o.currency, clock.now())
    return ok([{**product_view(p), "skus": [sku_view(s, prices.get(s.id), avail[s.id], o.currency) for s in p.skus]} for p in rows], page=page, page_size=page_size, total=total)


@router.post("/products", status_code=201)
async def create_product(payload: ProductIn, request: Request, user: CurrentUser = Depends(require_permission("catalog", "create")), db: AsyncSession = Depends(get_db)):
    shop = await shop_for(db, user, payload.shop_id, "catalog", "create")
    vertical = (await db.execute(select(Merchant.vertical).where(Merchant.id == shop.merchant_id))).scalar()
    await write_lock(db)
    data = payload.model_dump(exclude={"skus", "synonyms"})
    # Pharmacy goods stay out of sight until a platform reviewer clears them (FR-024).
    p = Product(id=uuid.uuid4(), synonyms="\n".join(payload.synonyms), version=1, pharmacy_review="PENDING" if vertical == "PHARMACY" else "NONE", created_by=user.id, **data)
    db.add(p)
    await db.flush()
    for s in payload.skus:
        await add_sku(db, p, s)
    await audit(db, request, user, "CREATE", "Product", p.id, p.shop_id, new=payload.model_dump(mode="json"))
    await db.commit()
    return ok({"id": str(p.id)})


@router.patch("/products/{product_id}")
async def update_product(product_id: uuid.UUID, payload: ProductPatch, request: Request, user: CurrentUser = Depends(require_permission("catalog", "update")), db: AsyncSession = Depends(get_db)):
    await product_for(db, user, product_id, "update")
    p = await lock(db, Product, product_id, "Product", (selectinload(Product.modifiers),))
    check_version(p, payload.version)
    changes = payload.model_dump(exclude_unset=True, exclude={"version"})
    old = {k: getattr(p, k) for k in changes}
    for k, v in changes.items():
        if k == "synonyms":
            v = "\n".join(v or [])
        elif v is None and k not in ("available_from", "available_to"):
            continue
        setattr(p, k, v)
    p.version += 1
    await audit(db, request, user, "UPDATE", "Product", p.id, p.shop_id, old=old, new=changes)
    await db.commit()
    return ok(product_view(p))


@router.post("/products/{product_id}/image")
async def set_product_image(product_id: uuid.UUID, request: Request, file: UploadFile = File(...), user: CurrentUser = Depends(require_permission("catalog", "update")), db: AsyncSession = Depends(get_db)):
    await product_for(db, user, product_id, "update")
    data = await read_image(file)
    name = f"{uuid.uuid4().hex}.webp"
    await store_object(f"public/products/{name}", data, "image/webp")
    p = await lock(db, Product, product_id, "Product")
    p.image_ref, p.version = name, p.version + 1
    await audit(db, request, user, "UPDATE", "Product", p.id, p.shop_id, new={"image_ref": name})
    await db.commit()
    return ok({"image_ref": name, "version": p.version})


@router.get("/pharmacy-reviews")
async def list_pharmacy(user: CurrentUser = Depends(require_permission("merchants", "approve")), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Product).where(Product.pharmacy_review == "PENDING").order_by(Product.created_at).limit(200))).scalars().all()
    return ok([{"id": str(p.id), "title_km": p.title_km, "title_en": p.title_en, "category": p.category, "description_en": p.description_en} for p in rows])


@router.post("/products/{product_id}/pharmacy-review")
async def review_pharmacy(product_id: uuid.UUID, payload: ReviewIn, request: Request, user: CurrentUser = Depends(require_permission("merchants", "approve")), db: AsyncSession = Depends(get_db)):
    """Platform reviewer clears unrestricted pharmacy goods (FR-024). Prescription items are outside the product."""
    p = await lock(db, Product, product_id, "Product")
    if p.pharmacy_review == "NONE":
        raise conflict("INVALID_STATUS_TRANSITION", "This product does not need a pharmacy review")
    p.pharmacy_review, p.version = ("APPROVED" if payload.approve else "REFUSED"), p.version + 1
    await audit(db, request, user, "APPROVE" if payload.approve else "REJECT", "Product", p.id, p.shop_id, reason=payload.reason)
    await db.commit()
    return ok({"id": str(p.id), "pharmacy_review": p.pharmacy_review})


# ------------------------------------------------------------------------------------------------ variants, options, recipes
@router.post("/products/{product_id}/skus", status_code=201)
async def create_sku(product_id: uuid.UUID, payload: SkuIn, request: Request, user: CurrentUser = Depends(require_permission("catalog", "create")), db: AsyncSession = Depends(get_db)):
    p = await product_for(db, user, product_id, "create")
    await write_lock(db)
    s = await add_sku(db, p, payload)
    await audit(db, request, user, "CREATE", "Sku", s.id, p.shop_id, new=payload.model_dump())
    await db.commit()
    return ok(sku_view(s))


@router.patch("/skus/{sku_id}")
async def update_sku(sku_id: uuid.UUID, payload: SkuPatch, request: Request, user: CurrentUser = Depends(require_permission("catalog", "update")), db: AsyncSession = Depends(get_db)):
    """API-016. Code and tracking never change: receipts and stock history point at them."""
    await sku_for(db, user, sku_id, "update")
    s = await lock(db, Sku, sku_id, "SKU")
    check_version(s, payload.version)
    changes = payload.model_dump(exclude_unset=True, exclude={"version"})
    for k, v in changes.items():
        if v is not None or k == "barcode":
            setattr(s, k, v)
    s.version += 1
    try:
        await db.flush()
    except IntegrityError:
        raise conflict("DUPLICATE_SKU", "That barcode belongs to another active item", "បាកូដនេះមានរួចហើយ")
    await audit(db, request, user, "UPDATE", "Sku", s.id, s.shop_id, new=changes)
    await db.commit()
    return ok(sku_view(s))


@router.put("/products/{product_id}/modifiers")
async def set_modifiers(product_id: uuid.UUID, payload: List[ModifierIn], request: Request, user: CurrentUser = Depends(require_permission("catalog", "update")), db: AsyncSession = Depends(get_db)):
    await product_for(db, user, product_id, "update")
    if len({m.group_code for m in payload}) != len(payload):
        raise unprocessable("INVALID_INPUT", "Each option group needs its own code")
    for m in payload:
        if m.max_count < m.min_count or len({c.code for c in m.choices}) != len(m.choices) or m.min_count > sum(c.active for c in m.choices):
            raise unprocessable("INVALID_INPUT", f"Check the limits and choices of {m.name_en or m.group_code}")
        for c in m.choices:
            for cur, amount in c.price.items():
                valid_amount(amount, cur, "Surcharge")
    p = await lock(db, Product, product_id, "Product", (selectinload(Product.modifiers),))
    p.modifiers.clear()
    await db.flush()
    for m in payload:
        d = m.model_dump(exclude={"choices"})
        choices = [{**c.model_dump(exclude={"price"}), "price": {k: f"{v:f}" for k, v in c.price.items()}} for c in m.choices]
        p.modifiers.append(Modifier(product_id=p.id, choices=choices, **d))
    p.version += 1
    await audit(db, request, user, "UPDATE", "Modifiers", p.id, p.shop_id, new={"groups": [m.group_code for m in payload]})
    await db.commit()
    return ok({"version": p.version})


@router.get("/skus/{sku_id}/components")
async def get_components(sku_id: uuid.UUID, user: CurrentUser = Depends(require_permission("catalog", "update")), db: AsyncSession = Depends(get_db)):
    await sku_for(db, user, sku_id, "update")
    g = await stock.load_graph(db, [sku_id])
    return ok([{"component_sku_id": str(c.component_sku_id), "code": g.skus[c.component_sku_id].code, "unit": g.skus[c.component_sku_id].unit, "factor": num(c.factor),
                "option_ref": c.option_ref, "revision": c.revision} for c in g.parts.get(sku_id, [])])


@router.put("/skus/{sku_id}/components")
async def set_components(sku_id: uuid.UUID, payload: List[ComponentIn], request: Request, user: CurrentUser = Depends(require_permission("catalog", "update")), db: AsyncSession = Depends(get_db)):
    """Save a new recipe revision (FR-021). Old revisions stay, and placed orders keep their own demand."""
    await sku_for(db, user, sku_id, "update")
    s = await lock(db, Sku, sku_id, "SKU")
    if s.tracking != "RECIPE":
        raise unprocessable("NOT_A_RECIPE", "Only recipe or pack items have components")
    if not payload or len({(c.component_sku_id, c.option_ref) for c in payload}) != len(payload):
        raise unprocessable("INVALID_INPUT", "List each component once, with at least one component")
    ids = {c.component_sku_id for c in payload}
    if len((await db.execute(select(Sku.id).where(Sku.id.in_(ids), Sku.shop_id == s.shop_id))).scalars().all()) != len(ids):
        raise not_found("Component SKU")
    await stock.assert_no_cycle(db, s.id, ids)
    last = (await db.execute(select(Component.revision).where(Component.sku_id == s.id).order_by(Component.revision.desc()).limit(1))).scalar() or 0
    for c in payload:
        db.add(Component(sku_id=s.id, revision=last + 1, **c.model_dump()))
    s.version += 1
    await audit(db, request, user, "UPDATE", "Recipe", s.id, s.shop_id, new={"revision": last + 1, "components": [c.model_dump(mode="json") for c in payload]})
    await db.commit()
    return ok({"revision": last + 1, "version": s.version})


# ------------------------------------------------------------------------------------------------ prices and listing
@router.get("/tax-codes")
async def list_tax_codes(user: CurrentUser = Depends(require_permission("catalog", "view")), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(TaxCode).where(TaxCode.is_active == True).order_by(TaxCode.code))).scalars().all()  # noqa: E712
    return ok([{"code": t.code, "name_en": t.name_en, "name_km": t.name_km, "rate_pct": num(t.rate_pct), "inclusive": t.is_inclusive} for t in rows])


@router.post("/prices", status_code=201)
async def create_price(payload: PriceIn, request: Request, user: CurrentUser = Depends(require_permission("catalog", "create")), db: AsyncSession = Depends(get_db)):
    """API-017. Two active prices for the same branch, SKU, currency and tier can never overlap (FR-022)."""
    o = await outlet_for(db, user, payload.outlet_id, "catalog", "create")
    s = await sku_for(db, user, payload.sku_id, "create")
    if s.shop_id != o.shop_id:
        raise not_found("SKU")
    valid_amount(payload.amount, payload.currency, "Price")
    if not (await db.execute(select(TaxCode.id).where(TaxCode.code == payload.tax_code, TaxCode.is_active == True))).first():  # noqa: E712
        raise unprocessable("INVALID_INPUT", "Choose a valid tax code")
    start, end = payload.starts_at or clock.now(), payload.ends_at
    if start.tzinfo is None or (end is not None and end.tzinfo is None):
        raise unprocessable("INVALID_INPUT", "Send times with a time zone")
    if end is not None and end <= start:
        raise unprocessable("INVALID_INPUT", "The end must be after the start")
    await lock(db, Sku, s.id, "SKU")  # serialises tariff changes of this SKU
    same = (
        await db.execute(select(Price).where(Price.outlet_id == o.id, Price.sku_id == s.id, Price.currency == payload.currency, Price.tier == payload.tier))
    ).scalars().all()
    overlap = [p for p in same if (p.ends_at is None or p.ends_at > start) and (end is None or p.starts_at < end)]
    if payload.replace_current and len(overlap) == 1 and overlap[0].ends_at is None and overlap[0].starts_at < start:
        overlap[0].ends_at, overlap[0].version = start, overlap[0].version + 1
    elif overlap:
        raise conflict("PRICE_OVERLAP", "Another price is already active in this period", "មានតម្លៃផ្សេងក្នុងរយៈពេលនេះរួចហើយ")
    p = Price(id=uuid.uuid4(), starts_at=start, ends_at=end, version=len(same) + 1, created_by=user.id, **payload.model_dump(exclude={"starts_at", "ends_at", "replace_current"}))
    db.add(p)
    await db.flush()
    await audit(db, request, user, "CREATE", "Price", p.id, o.shop_id, new=payload.model_dump(mode="json"))
    await db.commit()
    return ok({"id": str(p.id), "version": p.version})


@router.get("/skus/{sku_id}/prices")
async def price_history(sku_id: uuid.UUID, outlet_id: uuid.UUID, user: CurrentUser = Depends(require_permission("catalog", "update")), db: AsyncSession = Depends(get_db)):
    await outlet_for(db, user, outlet_id, "catalog", "update")
    rows = (await db.execute(select(Price).where(Price.sku_id == sku_id, Price.outlet_id == outlet_id).order_by(Price.starts_at.desc()))).scalars().all()
    return ok([{"id": str(p.id), "amount": show(p.amount, p.currency), "currency": p.currency, "tax_code": p.tax_code, "version": p.version,
                "starts_at": p.starts_at.isoformat(), "ends_at": p.ends_at.isoformat() if p.ends_at else None} for p in rows])


@router.put("/outlets/{outlet_id}/listings/{sku_id}")
async def set_listing(outlet_id: uuid.UUID, sku_id: uuid.UUID, payload: ListingIn, request: Request, user: CurrentUser = Depends(require_permission("catalog", "update")), db: AsyncSession = Depends(get_db)):
    """Suspend one item at one branch, or hide it when low. New stock never lifts a suspension (FR-083)."""
    o = await outlet_for(db, user, outlet_id, "catalog", "update")
    await sku_for(db, user, sku_id, "update")
    await write_lock(db)
    row = (await db.execute(select(Listing).where(Listing.outlet_id == o.id, Listing.sku_id == sku_id))).scalar_one_or_none()
    if row is None:
        row = Listing(outlet_id=o.id, sku_id=sku_id, suspended=False, hide_low=False)
        db.add(row)
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(row, k, v)
    await audit(db, request, user, "UPDATE", "Listing", sku_id, o.shop_id, new=payload.model_dump(exclude_none=True))
    await db.commit()
    return ok({"suspended": row.suspended, "hide_low": row.hide_low})


# ------------------------------------------------------------------------------------------------ reviewed imports
def review_rows(rows: List[Dict[str, Any]], existing: set[str], currency: str) -> List[Dict[str, Any]]:
    """Flag what a person must fix before publication: unreadable price, unknown unit, duplicates (FR-012, FR-031)."""
    seen: Dict[str, int] = {}
    for r in rows:
        if r["sku"] and not r["skip"]:
            seen[r["sku"].lower()] = seen.get(r["sku"].lower(), 0) + 1
    for r in rows:
        issues = []
        try:
            valid_amount(Decimal(re.sub(r"[,\s៛$]", "", r["price"])), currency)
        except (InvalidOperation, Exception):
            issues.append("PRICE")
        if not r["title_km"] and not r["title_en"]:
            issues.append("TITLE")
        if not re.match(r"^[A-Za-z0-9._-]{1,40}$", r["sku"]):
            issues.append("SKU")
        elif seen.get(r["sku"].lower(), 0) > 1:
            issues.append("DUPLICATE_ROW")
        elif r["sku"].lower() in existing:
            issues.append("EXISTS")
        if r["unit"] not in UNITS:
            issues.append("UNIT")
        r["issues"] = [] if r["skip"] else issues
    return rows


def parse_menu(text: str) -> List[Dict[str, Any]]:
    """Manual fallback for photo extraction: one item per line, `SKU | Khmer | English | category | price`, any order of names kept."""
    out = []
    for n, raw in enumerate((x.strip() for x in text.splitlines()), start=1):
        if not raw:
            continue
        cells = [c.strip() for c in re.split(r"\s*[|\t;]\s*", raw)]
        price = cells.pop() if len(cells) > 1 and re.search(r"\d", cells[-1]) else ""
        sku = cells.pop(0) if cells and re.match(r"^[A-Za-z0-9._-]{1,40}$", cells[0]) and len(cells) > 1 else f"ITEM-{n:03d}"
        km = next((c for c in cells if re.search(r"[\u1780-\u17FF]", c)), "")
        latin = [c for c in cells if c != km]
        out.append({"sku": sku, "title_km": km, "title_en": latin[0] if latin else "", "category": latin[1] if len(latin) > 1 else "", "unit": "EA", "price": price, "skip": False})
    return out


async def import_for(db: AsyncSession, user: CurrentUser, import_id: uuid.UUID, action: str) -> tuple[CatalogImport, Outlet]:
    row = await lock(db, CatalogImport, import_id, "Import")
    return row, await outlet_for(db, user, row.outlet_id, "catalog", action)


def import_view(i: CatalogImport) -> Dict[str, Any]:
    return {"id": str(i.id), "outlet_id": str(i.outlet_id), "operation_key": i.operation_key, "status": i.status, "version": i.version, "result": i.result,
            "pages": [{"page": p["page"], "checksum": p["checksum"][:12]} for p in i.pages], "rows": i.candidates,
            "needs_review": sum(bool(r["issues"]) for r in i.candidates), "created_at": i.created_at.isoformat()}


async def _set_rows(db: AsyncSession, imp: CatalogImport, o: Outlet, rows: List[Dict[str, Any]]) -> None:
    codes = [r["sku"] for r in rows]
    existing = {c.lower() for c in (await db.execute(select(Sku.code).where(Sku.shop_id == o.shop_id, Sku.code.in_(codes)))).scalars()}
    imp.candidates, imp.version = review_rows(rows, existing, o.currency), imp.version + 1


@router.get("/catalog/imports")
async def list_imports(outlet_id: uuid.UUID, user: CurrentUser = Depends(require_permission("catalog", "manage")), db: AsyncSession = Depends(get_db)):
    await outlet_for(db, user, outlet_id, "catalog", "manage")
    rows = (await db.execute(select(CatalogImport).where(CatalogImport.outlet_id == outlet_id).order_by(CatalogImport.created_at.desc()).limit(30))).scalars().all()
    return ok([import_view(i) for i in rows])


@router.post("/catalog/imports", status_code=202)
async def upload_import_page(
    request: Request, outlet_id: uuid.UUID = Form(...), operation_key: str = Form(..., min_length=8, max_length=80), page: int = Form(1, ge=1, le=20),
    file: Optional[UploadFile] = File(default=None), user: CurrentUser = Depends(require_permission("catalog", "manage")), db: AsyncSession = Depends(get_db),
):
    """API-010. Pages arrive one by one under one operation key, so a failed page can be retried alone (FR-011)."""
    o = await outlet_for(db, user, outlet_id, "catalog", "manage")
    data = await read_image(file) if file else None
    await write_lock(db)
    find = select(CatalogImport).where(CatalogImport.outlet_id == o.id, CatalogImport.operation_key == operation_key).with_for_update().execution_options(populate_existing=True)
    imp = (await db.execute(find)).scalar_one_or_none()
    if imp is None:
        try:
            async with db.begin_nested():
                imp = CatalogImport(id=uuid.uuid4(), outlet_id=o.id, operation_key=operation_key, pages=[], candidates=[], status="REVIEW", version=1, created_by=user.id)
                db.add(imp)
                await db.flush()
        except IntegrityError:
            imp = (await db.execute(find)).scalar_one()
    if data is not None:
        checksum = hashlib.sha256(data).hexdigest()
        if not any(p["page"] == page and p["checksum"] == checksum for p in imp.pages):
            if imp.status != "REVIEW":
                raise conflict("INVALID_STATUS_TRANSITION", "This import was already approved")
            key = f"private/imports/{imp.id.hex}/{page}-{checksum[:16]}.webp"
            await store_object(key, data, "image/webp")
            imp.pages = sorted([p for p in imp.pages if p["page"] != page] + [{"page": page, "blob_key": key, "checksum": checksum}], key=lambda p: p["page"])
            imp.version += 1
            await audit(db, request, user, "UPLOAD", "CatalogImport", imp.id, o.shop_id, new={"page": page})
    await db.commit()
    return ok(import_view(imp))


@router.get("/catalog/imports/{import_id}/pages/{page}")
async def view_import_page(import_id: uuid.UUID, page: int, user: CurrentUser = Depends(require_permission("catalog", "manage")), db: AsyncSession = Depends(get_db)):
    imp = (await db.execute(select(CatalogImport).where(CatalogImport.id == import_id))).scalar_one_or_none()
    if imp is None:
        raise not_found("Import")
    await outlet_for(db, user, imp.outlet_id, "catalog", "manage")
    key = next((p["blob_key"] for p in imp.pages if p["page"] == page), None)
    data = await load_object(key, "MINIO") if key else None
    if data is None:
        raise not_found("Page")
    return Response(data, media_type="image/webp", headers={"Cache-Control": "private, no-store"})


@router.put("/catalog/imports/{import_id}/rows")
async def edit_import_rows(import_id: uuid.UUID, payload: RowsIn, user: CurrentUser = Depends(require_permission("catalog", "manage")), db: AsyncSession = Depends(get_db)):
    imp, o = await import_for(db, user, import_id, "manage")
    check_version(imp, payload.version)
    if imp.status != "REVIEW":
        raise conflict("INVALID_STATUS_TRANSITION", "This import was already approved")
    await _set_rows(db, imp, o, [r.model_dump() for r in payload.rows])
    await db.commit()
    return ok(import_view(imp))


@router.post("/catalog/imports/{import_id}/parse")
async def parse_import_text(import_id: uuid.UUID, payload: ParseIn, user: CurrentUser = Depends(require_permission("catalog", "manage")), db: AsyncSession = Depends(get_db)):
    imp, o = await import_for(db, user, import_id, "manage")
    check_version(imp, payload.version)
    if imp.status != "REVIEW":
        raise conflict("INVALID_STATUS_TRANSITION", "This import was already approved")
    await _set_rows(db, imp, o, parse_menu(payload.text))
    await db.commit()
    return ok(import_view(imp))


@router.post("/catalog/imports/{import_id}/approve")
async def approve_import(import_id: uuid.UUID, payload: VersionIn, request: Request, user: CurrentUser = Depends(require_permission("catalog", "approve")), db: AsyncSession = Depends(get_db)):
    """API-011. Publishes reviewed rows once; repeating it returns the first result (FR-013)."""
    imp, o = await import_for(db, user, import_id, "approve")
    if imp.status == "APPROVED":
        return ok({**(imp.result or {}), "replay": True})
    check_version(imp, payload.version)
    await _set_rows(db, imp, o, [dict(r) for r in imp.candidates])  # SKUs may have been added since the last review
    blocked = [{"row": n, "sku": r["sku"], "issues": r["issues"]} for n, r in enumerate(imp.candidates, start=1) if r["issues"]]
    todo = [r for r in imp.candidates if not r["skip"]]
    if blocked or not todo:
        raise conflict("ROWS_BLOCKED", "Fix or skip the marked rows first", "សូមកែ ឬរំលងជួរដែលមានបញ្ហា", blocked)
    vertical = (await db.execute(select(Merchant.vertical).join_from(Merchant, Outlet, Outlet.id == o.id).where(Merchant.id == (await shop_for(db, user, o.shop_id, "catalog", "approve")).merchant_id))).scalar()
    made = []
    for r in todo:
        p = Product(id=uuid.uuid4(), shop_id=o.shop_id, title_km=r["title_km"] or r["title_en"], title_en=r["title_en"] or r["title_km"], category=r["category"] or "Other",
                    synonyms="", visibility="VISIBLE", pharmacy_review="PENDING" if vertical == "PHARMACY" else "NONE", version=1, created_by=user.id)
        db.add(p)
        await db.flush()
        s = await add_sku(db, p, SkuIn(code=r["sku"], unit=r["unit"]))
        db.add(Price(outlet_id=o.id, sku_id=s.id, currency=o.currency, tier="RETAIL", amount=Decimal(re.sub(r"[,\s៛$]", "", r["price"])), starts_at=clock.now(), tax_code="ZERO", version=1))
        made.append(s.code)
    imp.status, imp.reviewer_id, imp.result = "APPROVED", user.id, {"created": made, "skipped": len(imp.candidates) - len(todo)}
    await audit(db, request, user, "APPROVE", "CatalogImport", imp.id, o.shop_id, new=imp.result)
    await db.commit()
    return ok({**imp.result, "replay": False})
