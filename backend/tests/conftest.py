import asyncio
import os
import tempfile
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{_tmp_db.name}"
if "TEST_DATABASE_URL" in os.environ and "test" not in os.environ["TEST_DATABASE_URL"].rsplit("/", 1)[-1]:
    raise RuntimeError("The tests drop every table: the database name in TEST_DATABASE_URL must contain 'test'")
os.environ["ENVIRONMENT"] = "test"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="kso-test-")

from app.core.database import AsyncSessionLocal, Base, engine  # noqa: E402
from app.api.v1.auth import _login_attempts  # noqa: E402
from app.main import app  # noqa: E402
from app.services import clock  # noqa: E402
from app.services.seed import seed_initial_data  # noqa: E402


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        await seed_initial_data(db)
    yield
    await engine.dispose()
    try:
        os.unlink(_tmp_db.name)
    except OSError:
        pass


@pytest.fixture(autouse=True)
def real_time():
    """Tests move the clock instead of sleeping; put it back afterwards."""
    _login_attempts.clear()
    yield
    _login_attempts.clear()
    clock.reset()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def login_as(client: AsyncClient, username: str, password: str) -> str:
    resp = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["access_token"]
