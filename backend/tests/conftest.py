import asyncio
import os
import sys
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path

# Settings must exist before `app.main` is imported (it builds the app at import time).
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "postgresql://unused@localhost/unused")
os.environ.setdefault("JWT_SECRET", "test-secret-test-secret-test-secret-0123")
# Cheap Argon2 parameters keep the suite fast; production uses the TBD-2 values.
os.environ.setdefault("ARGON2_TIME_COST", "1")
os.environ.setdefault("ARGON2_MEMORY_KIB", "1024")

import httpx  # noqa: E402
import psycopg  # noqa: E402
import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from pydantic import SecretStr  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import migrate  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.deps import get_db  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.main import create_app  # noqa: E402


class FakeConn:
    """Answers the catalog queries without a database."""

    def __init__(self, rows: dict[str, list[dict]]) -> None:
        self._rows = rows
        self._result: list[dict] = []

    async def execute(self, sql: str, *_: object) -> "FakeConn":
        table = "service_categories" if "service_categories" in sql else "cities"
        self._result = self._rows.get(table, [])
        return self

    async def fetchall(self) -> list[dict]:
        return self._result


class FakeDatabase:
    def __init__(self, healthy: bool = True, rows: dict[str, list[dict]] | None = None) -> None:
        self.healthy = healthy
        self.rows = rows or {}

    async def ping(self, wait_s: float = 5.0) -> bool:
        return self.healthy

    @asynccontextmanager
    async def connection(self) -> AsyncIterator[FakeConn]:
        yield FakeConn(self.rows)


@pytest.fixture
def fake_db() -> FakeDatabase:
    return FakeDatabase(
        rows={
            "service_categories": [
                {
                    "category_id": 1,
                    "name_en": "Plumber",
                    "name_roman_urdu": "Nalkay wala",
                    "icon_key": "droplets",
                },
            ],
            "cities": [{"city_id": 1, "name": "Islamabad"}],
        }
    )


@pytest.fixture
def app(fake_db: FakeDatabase):  # type: ignore[no-untyped-def]
    application = create_app()
    application.dependency_overrides[get_db] = lambda: fake_db
    return application


@pytest.fixture
async def client(app) -> AsyncIterator[httpx.AsyncClient]:  # type: ignore[no-untyped-def]
    transport = httpx.ASGITransport(app=app)  # lifespan not run: no real pool is opened
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
def customer_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(1, is_worker=False)}"}


@pytest.fixture
def worker_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(2, is_worker=True)}"}


def pytest_asyncio_loop_factories(config, item):  # type: ignore[no-untyped-def]
    # psycopg's async driver cannot use Windows' default Proactor loop.
    if sys.platform == "win32":
        return {"selector": asyncio.SelectorEventLoop}
    return None


# --- Real PostgreSQL (set TEST_DATABASE_URL to a disposable database: it is wiped) ---------


@pytest.fixture(scope="session")
def pg_url() -> Iterator[str]:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    yield url


@pytest.fixture(scope="session")
def schema(pg_url: str) -> Iterator[str]:
    """Rebuild the schema once per run from the real migrations + catalog seed."""
    with psycopg.connect(pg_url, autocommit=True) as conn:
        migrate.reset(conn)
        migrate.up(conn)
        migrate.seed(conn)
    yield pg_url


def _wipe_accounts(url: str) -> None:
    # Every business table hangs off users, so this empties all but the catalog.
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("TRUNCATE users RESTART IDENTITY CASCADE")


@pytest.fixture
async def db_app(schema: str) -> AsyncIterator[FastAPI]:
    """The real app on the test database, with a fresh login throttle and no accounts."""
    _wipe_accounts(schema)
    settings = get_settings().model_copy(update={"database_url": SecretStr(schema)})
    application = create_app(settings)
    await application.state.db.open()
    await application.state.db.pool.wait()
    try:
        yield application
    finally:
        await application.state.db.close()
        _wipe_accounts(schema)


@pytest.fixture
async def db_client(db_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=db_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
