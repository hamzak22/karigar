"""Catalog data access. SQL lives only in repositories (NFR-MNT-1, NFR-SEC-4)."""

from app.core.db import Conn


async def list_categories(conn: Conn) -> list[dict]:
    cur = await conn.execute(
        "SELECT category_id, name_en, name_roman_urdu, icon_key "
        "FROM service_categories ORDER BY name_en"
    )
    return await cur.fetchall()


async def city_exists(conn: Conn, city_id: int) -> bool:
    cur = await conn.execute("SELECT 1 FROM cities WHERE city_id = %s", (city_id,))
    return await cur.fetchone() is not None


async def list_cities(conn: Conn) -> list[dict]:
    cur = await conn.execute("SELECT city_id, name FROM cities ORDER BY name")
    return await cur.fetchall()


async def existing_category_ids(conn: Conn, category_ids: list[int]) -> set[int]:
    cur = await conn.execute(
        "SELECT category_id FROM service_categories WHERE category_id = ANY(%s)",
        (category_ids,),
    )
    return {row["category_id"] for row in await cur.fetchall()}
