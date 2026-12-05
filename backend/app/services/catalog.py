"""F3 Service category catalog: read-only, data changes only via seed scripts (REQ-CAT-4)."""

from app.core.db import Database
from app.repositories import catalog as repo
from app.schemas.catalog import Category, City


async def list_categories(db: Database) -> list[Category]:
    async with db.connection() as conn:
        return [Category(**row) for row in await repo.list_categories(conn)]


async def list_cities(db: Database) -> list[City]:
    async with db.connection() as conn:
        return [City(**row) for row in await repo.list_cities(conn)]
