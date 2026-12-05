"""Reviews and the worker rating they drive: SQL only (NFR-MNT-1)."""

from psycopg import errors

from app.core.db import Conn
from app.core.errors import Conflict


def already_reviewed() -> Conflict:
    return Conflict("ALREADY_REVIEWED", "You have already reviewed this booking.")


async def exists_for_booking(conn: Conn, booking_id: int) -> bool:
    cur = await conn.execute("SELECT 1 FROM reviews WHERE booking_id = %s", (booking_id,))
    return await cur.fetchone() is not None


async def insert_review(
    conn: Conn,
    *,
    booking_id: int,
    customer_id: int,
    worker_id: int,
    rating: int,
    comment: str | None,
) -> dict:
    try:
        cur = await conn.execute(
            """
            INSERT INTO reviews (booking_id, customer_id, worker_id, rating, comment)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING review_id, booking_id, worker_id, rating, comment, created_at
            """,
            (booking_id, customer_id, worker_id, rating, comment),
        )
    except errors.UniqueViolation as exc:  # REQ-REV-3 backstop
        if exc.diag.constraint_name == "one_review_per_booking":
            raise already_reviewed() from None
        raise
    row = await cur.fetchone()
    if row is None:
        raise RuntimeError("review insert returned no row")
    return row


async def recalculate_rating(conn: Conn, worker_id: int) -> None:
    """Recompute the worker's average and count from the stored reviews, in the caller's
    transaction, so they can never drift (REQ-REV-4, BR-13).

    The profile row is locked in its own statement first. Under READ COMMITTED each statement
    sees the data committed before it starts, so once this lock is held the recount below sees
    every other review already committed for the worker. (Computing inside the UPDATE alone
    would use a snapshot taken before waiting for the lock, and could miss one.)
    """
    await conn.execute("SELECT 1 FROM worker_profiles WHERE user_id = %s FOR UPDATE", (worker_id,))
    await conn.execute(
        """
        UPDATE worker_profiles wp
        SET avg_rating = s.avg, rating_count = s.cnt
        FROM (SELECT coalesce(avg(rating), 0)::numeric(3,2) AS avg, count(*) AS cnt
              FROM reviews WHERE worker_id = %(wid)s) s
        WHERE wp.user_id = %(wid)s
        """,
        {"wid": worker_id},
    )
