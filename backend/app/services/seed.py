"""Idempotent seed: roles, permissions, settings and tax codes everywhere; demo people and the SRS sample shop in development only."""
from datetime import timedelta
from decimal import Decimal
import logging
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rbac import DEFAULT_RBAC_MATRIX, MODULES, ROLE_DEFINITIONS, parse_flags
from app.core.security import hash_password
from app.models.auth import Role, RolePermission, SystemSetting, TaxCode, User
from app.models.b2b import BusinessAccount, CompanyMember, ContractPrice
from app.models.catalog import Component, Modifier, Price, Product, Sku
from app.models.delivery import DeliveryZone
from app.models.identity import Grant
from app.models.loyalty import Voucher
from app.models.merchant import DiningTable, Merchant, MerchantDecision, Outlet, QrLink, ReceiverProfile, Shop
from app.models.money import Terminal
from app.models.orders import Station
from app.models.promotions import ComboBundle
from app.models.reviews import ShopReview
from app.models.settlement import JournalLine
from app.services import clock, stock, vault

log = logging.getLogger("app.seed")

# (username, password, role_code, full_name_en, full_name_km, email)
# Keep in sync with DEMO_ACCOUNTS in frontend/src/app/login/page.tsx and README.md.
SEED_USERS = [
    ("admin", "Admin@2026!", "SUPER_ADMIN", "Platform Administrator", "អ្នកគ្រប់គ្រងប្រព័ន្ធ", "admin@example.com"),
    ("owner", "Owner@2026!", "MERCHANT_OWNER", "Chan Dara", "ចាន់ ដារ៉ា", "owner@example.com"),
    ("cashier", "Cashier@2026!", "CASHIER", "Sok Lina", "សុខ លីណា", "cashier@example.com"),
    ("kitchen", "Kitchen@2026!", "KITCHEN", "Kim Vuthy", "គឹម វុទ្ធី", "kitchen@example.com"),
    ("finance", "Finance@2026!", "FINANCE", "Ly Sophea", "លី សុភា", "finance@example.com"),
    # __SEED_USERS__
]
TAX_CODES = [
    ("ZERO", "No tax", "មិនមានពន្ធ", "0", False),
    ("VAT10", "VAT 10% added", "អាករ ១០% បន្ថែម", "10", False),
    ("VAT10IN", "VAT 10% included", "អាករ ១០% រួមបញ្ចូល", "10", True),
]
ALL_DAY = {d: ["00:00", "24:00"] for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}


async def sync_roles_and_permissions(db: AsyncSession) -> dict[str, Role]:
    roles: dict[str, Role] = {r.code: r for r in (await db.execute(select(Role))).scalars().all()}
    for code, (name_en, name_km, desc) in ROLE_DEFINITIONS.items():
        if code not in roles:
            role = Role(code=code, name_en=name_en, name_km=name_km, description=desc, is_system=True)
            db.add(role)
            await db.flush()
            roles[code] = role
    for code, role in roles.items():
        existing = {
            p.module for p in (await db.execute(select(RolePermission).where(RolePermission.role_id == role.id))).scalars().all()
        }
        matrix = DEFAULT_RBAC_MATRIX.get(code, {})
        for mod in MODULES:
            if mod not in existing:
                db.add(RolePermission(role_id=role.id, module=mod, **parse_flags(matrix.get(mod, ""))))
    await db.flush()
    return roles


async def seed_users(db: AsyncSession, roles: dict[str, Role]) -> dict[str, User]:
    s = get_settings()
    wanted = SEED_USERS
    if not s.is_dev:
        wanted = [("admin", s.INITIAL_ADMIN_PASSWORD, *SEED_USERS[0][2:])] if s.INITIAL_ADMIN_PASSWORD else []
    users = {u.username: u for u in (await db.execute(select(User))).scalars().all()}
    if not users and not wanted:
        log.warning("No administrator exists. Set INITIAL_ADMIN_PASSWORD and start again.")
    for username, password, role_code, name_en, name_km, email in wanted:
        if username not in users:
            users[username] = User(username=username, email=email, password_hash=hash_password(password), full_name_en=name_en, full_name_km=name_km, phone="012000000", role_id=roles[role_code].id)
            db.add(users[username])
    await db.flush()
    return users


async def seed_initial_data(db: AsyncSession) -> None:
    roles = await sync_roles_and_permissions(db)
    if (await db.execute(select(SystemSetting).limit(1))).scalar_one_or_none() is None:
        db.add(SystemSetting(primary_currency="KHR", secondary_currency="USD", khr_rounding_step=1))
    have = set((await db.execute(select(TaxCode.code))).scalars())
    for code, en, km, rate, inclusive in TAX_CODES:
        if code not in have:
            db.add(TaxCode(code=code, name_en=en, name_km=km, rate_pct=Decimal(rate), is_inclusive=inclusive))
    users = await seed_users(db, roles)
    if get_settings().is_dev and (await db.execute(select(Shop.id).where(Shop.slug == "chan-cafe"))).first() is None:
        await seed_demo_shop(db, users)
    # __SEED_MASTER_DATA__
    await db.commit()


async def seed_demo_shop(db: AsyncSession, users: dict[str, User]) -> None:
    """The SRS sample: Chan Cafe with PP01 and SR01, iced latte KHR 8,000 and a snack at KHR 4,000."""
    now = clock.now()
    since = now - timedelta(minutes=1)
    owner, admin = users["owner"], users["admin"]
    m = Merchant(id=uuid.uuid4(), owner_id=owner.id, legal_name="Chan Cafe Co., Ltd.", display_name_km="ចាន់ កាហ្វេ", display_name_en="Chan Cafe", vertical="CAFE", contact_phone="+85512345678",
                 application_state="ACTIVE", reviewer_id=admin.id, decision_at=now, version=3, created_by=owner.id)
    db.add(m)
    await db.flush()
    db.add(MerchantDecision(merchant_id=m.id, reviewed_version=2, decision="APPROVE", reason="Demo merchant", reviewer_id=admin.id, snapshot={}))
    shop = Shop(id=uuid.uuid4(), merchant_id=m.id, slug="chan-cafe", telegram_ref="shop_chan_cafe", name_km="ចាន់ កាហ្វេ", name_en="Chan Cafe", theme={"accent": "#0f766e"}, publication="PUBLISHED", version=1)
    db.add(shop)
    await db.flush()

    outlets = {}
    for code, en, km, province, khan, sangkat in (
        ("PP01", "Riverside, Phnom Penh", "មាត់ទន្លេ ភ្នំពេញ", "Phnom Penh", "Daun Penh", "Phsar Kandal"),
        ("SR01", "Old Market, Siem Reap", "ផ្សារចាស់ សៀមរាប", "Siem Reap", "Siem Reap", "Svay Dangkum"),
    ):
        o = Outlet(id=uuid.uuid4(), shop_id=shop.id, code=code, name_en=en, name_km=km, province=province, khan=khan, sangkat=sangkat, address=f"{sangkat}, {khan}", phone="023 000 000",
                   hours=ALL_DAY, cutoff_minutes=0, modes=["TABLE", "PICKUP", "DELIVERY"], currency="KHR", counter_tender=True, version=1)
        db.add(o)
        await db.flush()
        outlets[code] = o
        db.add_all([
            Station(outlet_id=o.id, code="BAR", name_en="Bar", name_km="បារ", kind="BAR", routing_rules={"categories": ["Drinks"]}),
            Station(outlet_id=o.id, code="KITCHEN", name_en="Kitchen", name_km="ផ្ទះបាយ", kind="KITCHEN", routing_rules={"categories": ["Food"]}),
            Station(outlet_id=o.id, code="PACK", name_en="Packing", name_km="វេចខ្ចប់", kind="PACKING", routing_rules={"categories": []}),
            Terminal(outlet_id=o.id, device_ref="POS-1", printer_profile="80MM"),
            ReceiverProfile(outlet_id=o.id, provider="sandbox", account_ref=f"chancafe.{code.lower()}@sandbox", payee_name="CHAN CAFE", currencies=["KHR", "USD"], state="ACTIVE",
                            requested_by=owner.id, approved_by=users["finance"].id),
        ])
        tables = [DiningTable(id=uuid.uuid4(), outlet_id=o.id, label=label) for label in ("T01", "T07", "T08")]
        db.add_all(tables)
        await db.flush()
        for kind, tid in [("SHOP", None), *(("TABLE", t.id) for t in tables)]:
            raw = vault.token()
            db.add(QrLink(outlet_id=o.id, table_id=tid, kind=kind, token_hash=vault.digest(raw), token_cipher=vault.encrypt(raw), revision=1))
    pp, sr = outlets["PP01"], outlets["SR01"]

    db.add_all([
        Grant(user_id=owner.id, shop_id=shop.id, role="MERCHANT_OWNER", start_at=since),
        Grant(user_id=users["finance"].id, shop_id=shop.id, role="FINANCE", start_at=since),
        Grant(user_id=users["cashier"].id, shop_id=shop.id, outlet_id=pp.id, role="CASHIER", start_at=since),
        Grant(user_id=users["kitchen"].id, shop_id=shop.id, outlet_id=pp.id, role="KITCHEN", start_at=since),
    ])

    async def product(en: str, km: str, category: str, skus: list[dict], price: str, synonyms: str = "", desc: tuple[str, str] = ("", ""), tax: str = "ZERO", visibility: str = "VISIBLE") -> tuple[Product, list[Sku]]:
        p = Product(id=uuid.uuid4(), shop_id=shop.id, title_en=en, title_km=km, category=category, synonyms=synonyms, description_en=desc[0], description_km=desc[1], visibility=visibility)
        db.add(p)
        await db.flush()
        made = []
        for d in skus:
            on_hand, low = d.pop("stock", None), d.pop("low", "0")
            s = Sku(id=uuid.uuid4(), shop_id=shop.id, product_id=p.id, attributes=d.pop("attributes", {}), **d)
            db.add(s)
            await db.flush()
            made.append(s)
            for o in (pp, sr):
                if s.sellable:
                    db.add(Price(outlet_id=o.id, sku_id=s.id, currency="KHR", tier="RETAIL", amount=Decimal(price), starts_at=since, tax_code=tax))
                if s.tracking == "STOCK":
                    b = await stock.ensure_balance(db, o.id, s.id)
                    b.low_at = Decimal(low)
                    if on_hand:
                        await stock.adjust(db, o.id, s.id, Decimal(on_hand), "RECEIPT", f"seed:{o.code}:{s.code}", "Opening stock")
        return p, made

    _, (beans,) = await product("Coffee beans", "គ្រាប់កាហ្វេ", "Ingredients", [{"code": "ING-BEAN", "unit": "G", "sellable": False, "stock": "9000", "low": "900"}], "0", visibility="HIDDEN")
    _, (milk,) = await product("Fresh milk", "ទឹកដោះគោស្រស់", "Ingredients", [{"code": "ING-MILK", "unit": "ML", "sellable": False, "stock": "80000", "low": "5000"}], "0", visibility="HIDDEN")
    _, (cup,) = await product("Cup and lid", "កែវ និងគម្រប", "Ingredients", [{"code": "ING-CUP", "unit": "EA", "sellable": False, "stock": "500", "low": "50"}], "0", visibility="HIDDEN")

    def drink_options(p: Product) -> list[Modifier]:
        return [
            Modifier(product_id=p.id, group_code="size", name_en="Size", name_km="ទំហំ", min_count=1, max_count=1, choices=[
                {"code": "M", "name_en": "Medium", "name_km": "មធ្យម", "price": {}, "active": True},
                {"code": "L", "name_en": "Large", "name_km": "ធំ", "price": {"KHR": "1500"}, "active": True}]),
            Modifier(product_id=p.id, group_code="sugar", name_en="Sugar", name_km="ស្ករ", min_count=0, max_count=1, choices=[
                {"code": "less", "name_en": "Less sugar", "name_km": "ស្ករតិច", "price": {}, "active": True},
                {"code": "none", "name_en": "No sugar", "name_km": "គ្មានស្ករ", "price": {}, "active": True}]),
        ]

    latte, (c1,) = await product("Iced latte", "ឡាតេទឹកកក", "Drinks", [{"code": "C1", "unit": "CUP", "tracking": "RECIPE"}], "8000", "coffee\nកាហ្វេទឹកដោះគោ",
                                 ("Espresso with cold fresh milk", "កាហ្វេអេស្ព្រេសសូជាមួយទឹកដោះគោស្រស់ត្រជាក់"))
    black, (c2,) = await product("Iced black coffee", "កាហ្វេខ្មៅទឹកកក", "Drinks", [{"code": "C2", "unit": "CUP", "tracking": "RECIPE"}], "6000", "americano\nកាហ្វេ",
                                 ("Strong and cold", "ខាប់ និងត្រជាក់"))
    db.add_all(drink_options(latte) + drink_options(black))
    for sku, parts in ((c1, ((beans, "18", None), (milk, "160", None), (milk, "60", "size:L"), (cup, "1", None))), (c2, ((beans, "18", None), (cup, "1", None)))):
        for part, factor, option in parts:
            db.add(Component(sku_id=sku.id, component_sku_id=part.id, factor=Decimal(factor), option_ref=option, revision=1))
    await product("Palm sugar cake", "នំស្ករត្នោត", "Snacks", [{"code": "S1", "barcode": "8841000000017", "stock": "40", "low": "5"}], "4000", "snack\ndessert\nបង្អែម",
                  ("Soft cake with Kampong Speu palm sugar", "នំទន់ជាមួយស្ករត្នោតកំពង់ស្ពឺ"))
    await product("Drinking water 500 ml", "ទឹកសុទ្ធ ៥០០ មល", "Snacks", [{"code": "W1", "unit": "BOTTLE", "barcode": "8841000000024", "stock": "120", "low": "24"}], "1500", "water\nទឹក")
    await product("Beef lok lak", "ឡុកឡាក់សាច់គោ", "Food", [{"code": "F1", "unit": "EA", "tracking": "NONE"}], "18000", "rice\nបាយ",
                  ("With rice, egg and Kampot pepper", "ជាមួយបាយ ពងមាន់ និងម្រេចកំពត"))
    await product("Chan Cafe T-shirt", "អាវយឺតចាន់ កាហ្វេ", "Merchandise", [
        {"code": "TS-BLK-M", "barcode": "8841000000031", "attributes": {"colour": "Black", "size": "M"}, "stock": "6", "low": "2"},
        {"code": "TS-BLK-L", "barcode": "8841000000048", "attributes": {"colour": "Black", "size": "L"}, "stock": "6", "low": "2"},
        {"code": "TS-WHT-M", "barcode": "8841000000055", "attributes": {"colour": "White", "size": "M"}, "stock": "4", "low": "2"},
    ], "35000", "shirt\nclothes\nអាវ", ("Heavy cotton", "កប្បាសក្រាស់"), tax="VAT10IN")

    # Phase 2 demo seed: M06 delivery zones (Z1 = KHR 3,000, Z2 = KHR 5,000), M08 B2B account, M16 voucher, M18 journal
    db.add_all([
        DeliveryZone(
            outlet_id=pp.id, code="Z1", name_en="Central Daun Penh (Z1)", name_km="ដូនពេញកណ្តាល (Z1)",
            khan="Daun Penh", sangkat="Phsar Kandal",
            polygon=[[11.555, 104.915], [11.555, 104.938], [11.578, 104.938], [11.578, 104.915]],
            priority=1, strategy="ZONE_FLAT", fee=Decimal("3000"), currency="KHR", revision=1, active=True,
        ),
        DeliveryZone(
            outlet_id=pp.id, code="Z2", name_en="Chamkar Mon & Toul Kork (Z2)", name_km="ចំការមន និងទួលគោក (Z2)",
            khan="Chamkar Mon", sangkat="Boeung Keng Kang",
            polygon=[[11.530, 104.890], [11.530, 104.950], [11.595, 104.950], [11.595, 104.890]],
            priority=2, strategy="ZONE_FLAT", fee=Decimal("5000"), currency="KHR", revision=1, active=True,
        ),
        DeliveryZone(
            outlet_id=sr.id, code="SR-Z1", name_en="Siem Reap Old Market (Z1)", name_km="ផ្សារចាស់ សៀមរាប (Z1)",
            khan="Siem Reap", sangkat="Svay Dangkum",
            polygon=[[13.345, 103.840], [13.345, 103.870], [13.375, 103.870], [13.375, 103.840]],
            priority=1, strategy="ZONE_FLAT", fee=Decimal("3000"), currency="KHR", revision=1, active=True,
        ),
    ])

    b2b_acc = BusinessAccount(
        id=uuid.uuid4(), shop_id=shop.id, company_name="Mekong Tech Co., Ltd.", registration_no="B2B-KH-2026-001",
        tier="WHOLESALE", credit_limit=Decimal("200"), credit_used=Decimal("0"), currency="USD", terms_days=30,
        state="ACTIVE", reviewed_by=owner.id, reviewed_at=now,
    )
    db.add(b2b_acc)
    await db.flush()
    db.add_all([
        CompanyMember(account_id=b2b_acc.id, identity_ref=f"user:{owner.id}", full_name="Chan Dara", duty="APPROVER", spend_limit=Decimal("500")),
        ContractPrice(account_id=b2b_acc.id, sku_id=c1.id, min_cases=1, units_per_case=6, unit_price=Decimal("1.50"), currency="USD", effective_from=since),
        Voucher(
            shop_id=shop.id, code="WELCOME2000", title_en="KHR 2,000 Off Merchandise", title_km="បញ្ចុះតម្លៃ ២,០០០ រៀល",
            discount_type="FIXED", discount_value=Decimal("2000"), currency="KHR", min_order_amount=Decimal("10000"),
            max_uses=200, exclude_delivery=True, exclusive=True,
            starts_at=since, ends_at=now + timedelta(days=180), active=True,
        ),
        JournalLine(
            shop_id=shop.id, outlet_id=pp.id, entry_no="JE-2026-0001", entry_date=now,
            account_code="1010", account_name="Cash & KHQR Clearing", debit=Decimal("120000"), credit=Decimal("0"),
            currency="KHR", source_type="OPENING", source_ref="seed:opening", description="Opening float & clearing balance",
        ),
        JournalLine(
            shop_id=shop.id, outlet_id=pp.id, entry_no="JE-2026-0001", entry_date=now,
            account_code="4000", account_name="Food & Beverage Sales", debit=Decimal("0"), credit=Decimal("120000"),
            currency="KHR", source_type="OPENING", source_ref="seed:opening", description="Opening revenue seed",
        ),
        ShopReview(
            shop_id=shop.id, buyer_ref="buyer:loyal1", buyer_name="Sokha M.", rating=5,
            comment="Fast table QR ordering and delicious palm sugar cake!", verified_purchase=True,
        ),
        ShopReview(
            shop_id=shop.id, buyer_ref="buyer:guest2", buyer_name="Dara P.", rating=4,
            comment="Great iced latte and smooth KHQR payment.", verified_purchase=True,
        ),
        ComboBundle(
            shop_id=shop.id, code="MORNING-COMBO", title_en="Iced Latte + Palm Sugar Cake Combo",
            title_km="ឈុតឡាតេទឹកកក + នំស្ករត្នោត", items_summary="1x Iced Latte (M) + 1x Palm Sugar Cake",
            bundle_price=Decimal("10000"), regular_price=Decimal("12000"), currency="KHR", start_hour=6, end_hour=24, active=True,
        ),
        ComboBundle(
            shop_id=shop.id, code="HAPPY-HOUR", title_en="Afternoon Coffee Happy Hour",
            title_km="ម៉ោងពិសេសកាហ្វេពេលរសៀល", items_summary="1x Iced Black Coffee (M)",
            bundle_price=Decimal("5000"), regular_price=Decimal("6000"), currency="KHR", start_hour=14, end_hour=17, active=True,
        ),
    ])
    await db.flush()
