"""Worker profiles, skills and the reviews shown on a profile: SQL only (NFR-MNT-1)."""

from app.core.db import Conn


async def get_profile(conn: Conn, worker_id: int) -> dict | None:
    cur = await conn.execute(
        """
        SELECT wp.user_id AS worker_id, u.full_name, u.city_id, c.name AS city_name,
               wp.bio, wp.experience_years, wp.availability, wp.avg_rating, wp.rating_count
        FROM worker_profiles wp
        JOIN users u USING (user_id)
        JOIN cities c ON c.city_id = u.city_id
        WHERE wp.user_id = %s
        """,
        (worker_id,),
    )
    return await cur.fetchone()


async def list_skills(conn: Conn, worker_id: int) -> list[dict]:
    cur = await conn.execute(
        """
        SELECT sc.category_id, sc.name_en, sc.name_roman_urdu, sc.icon_key, ws.hourly_rate
        FROM worker_skills ws
        JOIN service_categories sc USING (category_id)
        WHERE ws.worker_id = %s
        ORDER BY sc.name_en
        """,
        (worker_id,),
    )
    return await cur.fetchall()


async def update_profile(conn: Conn, worker_id: int, changes: dict[str, object]) -> None:
    """`changes` keys come from the request model, never from raw user input."""
    allowed = {"bio", "experience_years", "availability"}
    if not changes or not set(changes) <= allowed:
        raise ValueError(f"unexpected profile columns: {set(changes) - allowed}")
    assignments = ", ".join(f"{col} = %({col})s" for col in sorted(changes))
    await conn.execute(
        f"UPDATE worker_profiles SET {assignments} WHERE user_id = %(worker_id)s",  # noqa: S608
        {**changes, "worker_id": worker_id},
    )


async def lock_profile(conn: Conn, worker_id: int) -> bool:
    """Lock the profile row so two skill replacements for one worker run one after the other."""
    cur = await conn.execute(
        "SELECT 1 FROM worker_profiles WHERE user_id = %s FOR UPDATE", (worker_id,)
    )
    return await cur.fetchone() is not None


async def replace_skills(conn: Conn, worker_id: int, skills: list[tuple[int, int]]) -> None:
    await conn.execute("DELETE FROM worker_skills WHERE worker_id = %s", (worker_id,))
    if skills:
        async with conn.cursor() as cur:
            await cur.executemany(
                "INSERT INTO worker_skills (worker_id, category_id, hourly_rate) "
                "VALUES (%s, %s, %s)",
                [(worker_id, category_id, rate) for category_id, rate in skills],
            )


async def recent_reviews(conn: Conn, worker_id: int, limit: int = 5) -> list[dict]:
    cur = await conn.execute(
        """
        SELECT r.rating, r.comment, r.created_at,
               split_part(btrim(u.full_name), ' ', 1) AS customer_name
        FROM reviews r
        JOIN users u ON u.user_id = r.customer_id
        WHERE r.worker_id = %s
        ORDER BY r.created_at DESC, r.review_id DESC
        LIMIT %s
        """,
        (worker_id, limit),
    )
    return await cur.fetchall()
