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
    """Lock the profile row so two skill replacements for one worker run one after the other.
    False if there is no profile, or the account has been deleted."""
    cur = await conn.execute(
        "SELECT 1 FROM worker_profiles wp JOIN users u USING (user_id) "
        "WHERE wp.user_id = %s AND u.deleted_at IS NULL FOR UPDATE OF wp",
        (worker_id,),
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
               CASE WHEN u.deleted_at IS NULL THEN split_part(btrim(u.full_name), ' ', 1)
                    ELSE u.full_name END AS customer_name
        FROM reviews r
        JOIN users u ON u.user_id = r.customer_id
        WHERE r.worker_id = %s
        ORDER BY r.created_at DESC, r.review_id DESC
        LIMIT %s
        """,
        (worker_id, limit),
    )
    return await cur.fetchall()


# F9: sort orders come from this fixed lookup, never from user text (NFR-SEC-4).
SEARCH_ORDER = {
    "rating": "avg_rating DESC, rating_count DESC, hourly_rate ASC",
    "rate": "hourly_rate ASC, avg_rating DESC, rating_count DESC",
}


async def search(
    conn: Conn,
    *,
    viewer_id: int,
    category_id: int | None,
    city_id: int | None,
    min_rating: float | None,
    available_only: bool,
    sort: str,
    limit: int,
    offset: int,
) -> list[dict]:
    """Workers with at least one skill, one row each, over `v_worker_search` (REQ-SRCH-1 to 5).

    The view has one row per skill: rows are grouped per worker. With a trade filter, only
    workers holding that trade are kept and `hourly_rate` is their rate for it; otherwise it
    is their lowest rate. The viewer never finds themselves (no self-dealing).
    """
    order = SEARCH_ORDER[sort]  # KeyError on anything else: the router only lets these in
    cur = await conn.execute(
        f"""
        SELECT worker_id, full_name, city_id, city_name, bio, experience_years, availability,
               avg_rating, rating_count,
               min(v.hourly_rate) FILTER (
                 WHERE %(category_id)s::int IS NULL OR v.category_id = %(category_id)s
               ) AS hourly_rate,
               jsonb_agg(jsonb_build_object(
                 'category_id', v.category_id, 'name_en', v.name_en,
                 'name_roman_urdu', v.name_roman_urdu, 'icon_key', v.icon_key,
                 'hourly_rate', v.hourly_rate) ORDER BY v.name_en) AS skills
        FROM v_worker_search v
        WHERE v.worker_id <> %(me)s
          AND (%(city_id)s::int IS NULL OR v.city_id = %(city_id)s)
          AND (%(min_rating)s::numeric IS NULL
               OR round(v.avg_rating, 1) >= %(min_rating)s::numeric)
          AND (NOT %(available_only)s OR v.availability = 'AVAILABLE')
        GROUP BY worker_id, full_name, city_id, city_name, bio, experience_years,
                 availability, avg_rating, rating_count
        HAVING %(category_id)s::int IS NULL OR bool_or(v.category_id = %(category_id)s)
        ORDER BY {order}, worker_id
        LIMIT %(limit)s OFFSET %(offset)s
        """,  # noqa: S608 - `order` comes from SEARCH_ORDER; every value is a bound parameter
        {
            "me": viewer_id,
            "category_id": category_id,
            "city_id": city_id,
            "min_rating": min_rating,
            "available_only": available_only,
            "limit": limit,
            "offset": offset,
        },
    )
    return await cur.fetchall()
