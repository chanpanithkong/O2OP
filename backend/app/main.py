import asyncio
from contextlib import asynccontextmanager
import logging
import uuid
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import (
    auth, b2b, buyer_auth, catalog, customer_portal, dashboard, delivery, inventory, loyalty, merchants, notifications, orders, payments, pos, promotions, public_storefront, reports, reviews, settings as settings_router, settlements, storefront, telegram, users,
)
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal, Base, engine
from app.core.deps import get_client_ip
from app.core.exceptions import AppException, DeniedException
from app.services import paying
from app.services.common import record_audit_log
from app.services.seed import seed_initial_data
import app.models  # noqa: F401  (registers every table on Base.metadata)

settings = get_settings()
logger = logging.getLogger("app.worker")


def assert_safe_to_start() -> None:
    """Outside development the built-in secrets are public knowledge, so refuse to run with them."""
    if settings.is_dev:
        return
    weak = [k for k in ("JWT_SECRET_KEY", "DATA_KEY") if len(getattr(settings, k)) < 32 or "change" in getattr(settings, k)]
    if weak:
        raise RuntimeError(f"Set a random value of at least 32 characters for: {', '.join(weak)}")


async def _payment_loop() -> None:
    """Callbacks, missing notifications and expiry. Each pass is idempotent (FR-093, FR-098, FR-099)."""
    while True:
        try:
            await paying.run_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Payment worker pass failed; it will try again")
        await asyncio.sleep(max(1, settings.PAYMENT_WORKER_SECONDS))


async def _housekeeping_loop() -> None:
    """Periodic background jobs (reminders, overdue checks, notification sweeps).

    Put SRS 'System job' workflows here (e.g. WF "After-Service reminders"). Keep each job
    idempotent and record a BackgroundJobRun row.
    """
    interval = max(30, int(settings.HOUSEKEEPING_INTERVAL_SECONDS))
    try:
        await asyncio.sleep(5)
        while True:
            try:
                async with AsyncSessionLocal() as db:  # noqa: F841
                    pass  # __HOUSEKEEPING_JOBS__
            except Exception as exc:  # pragma: no cover
                logger.warning("Background housekeeping iteration failed: %s", exc)
            await asyncio.sleep(interval)
    except asyncio.CancelledError:
        return


@asynccontextmanager
async def lifespan(app: FastAPI):
    assert_safe_to_start()
    # Dev convenience: create tables on start-up. Production schema changes go through Alembic.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        await seed_initial_data(db)

    workers = []
    if settings.ENABLE_BACKGROUND_WORKER and settings.ENVIRONMENT != "test":
        workers = [asyncio.create_task(_housekeeping_loop()), asyncio.create_task(_payment_loop())]
    try:
        yield
    finally:
        for w in workers:
            w.cancel()
        await asyncio.gather(*workers, return_exceptions=True)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url="/docs",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_id_header(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    return response


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    if isinstance(exc, DeniedException):
        await _record_denial(request, exc)
    return JSONResponse(status_code=exc.status_code, content=exc.detail, headers=exc.headers)


async def _record_denial(request: Request, exc: DeniedException) -> None:
    """Keep who was refused what, without the private record itself (FR-134)."""
    a = exc.audit
    try:
        async with AsyncSessionLocal() as db:
            await record_audit_log(
                db, user_id=a["user_id"], role_code=a["role_code"], client_ip=get_client_ip(request), endpoint=str(request.url.path)[:200], action="DENIED",
                entity_type="Permission", entity_id=f"{a['module']}.{a['action']}", new_values={"status": exc.status_code}, shop_id=a["shop_id"],
            )
            await db.commit()
    except Exception:
        logger.exception("Could not record a denied request")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errs = [
        {
            "field": ".".join(str(x) for x in e.get("loc", [])),
            "message_en": e.get("msg", "Invalid input"),
            "message_km": "ទិន្នន័យបញ្ចូលមិនត្រឹមត្រូវ",
        }
        for e in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"success": False, "error": {"code": "ERR_VALIDATION_FAILED", "message": "Input validation failed", "details": errs}},
    )


@app.get("/health/live")
async def health_live():
    return {"status": "live", "service": "kampushop-backend"}


@app.get("/health/ready")
async def health_ready():
    return {"status": "ready", "version": settings.APP_VERSION}


api_routers = [
    auth.router,
    users.router,
    dashboard.router,
    notifications.router,
    settings_router.router,
    buyer_auth.router,
    merchants.router,
    catalog.router,
    storefront.router,
    orders.router,
    payments.router,
    pos.router,
    inventory.router,
    delivery.router,
    b2b.router,
    settlements.router,
    loyalty.router,
    telegram.router,
    reports.router,
    public_storefront.router,
    customer_portal.router,
    reviews.router,
    promotions.router,
]
for r in api_routers:
    app.include_router(r, prefix=settings.API_V1_PREFIX)
