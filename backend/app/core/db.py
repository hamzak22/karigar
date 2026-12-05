"""PostgreSQL connection pool and transaction helper (psycopg 3, async).

Repositories receive an `AsyncConnection`; services open the transaction so that one
business operation = one database transaction (NFR-REL-1, REQ-NTF-6).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool

from app.core.config import Settings

Conn = AsyncConnection[DictRow]


class Database:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: AsyncConnectionPool[Conn] | None = None

    async def open(self) -> None:
        kwargs: dict = {"row_factory": dict_row}
        if self._settings.db_transaction_pooler:
            kwargs["prepare_threshold"] = None
        self._pool = AsyncConnectionPool(
            conninfo=self._settings.database_url.get_secret_value(),
            min_size=self._settings.db_pool_min,
            max_size=self._settings.db_pool_max,
            kwargs=kwargs,
            check=AsyncConnectionPool.check_connection,
            open=False,
        )
        # wait=False: the API starts even while the free-tier database is waking up;
        # /api/health reports the database state instead of the process crashing.
        await self._pool.open(wait=False)

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    @property
    def pool(self) -> AsyncConnectionPool[Conn]:
        if self._pool is None:
            raise RuntimeError("Database pool is not open")
        return self._pool

    @asynccontextmanager
    async def connection(self) -> AsyncIterator[Conn]:
        """A pooled connection in autocommit-per-statement mode (for reads)."""
        async with self.pool.connection() as conn:
            yield conn

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[Conn]:
        """A pooled connection inside one transaction: commit on success, rollback on error."""
        async with self.pool.connection() as conn, conn.transaction():
            yield conn

    async def ping(self, wait_s: float = 5.0) -> bool:
        try:
            async with self.pool.connection(timeout=wait_s) as conn:
                await conn.execute("SELECT 1")
            return True
        except Exception:
            return False
