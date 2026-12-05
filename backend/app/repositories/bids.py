"""Bids: SQL only (NFR-MNT-1)."""

from psycopg import errors

from app.core.db import Conn
from app.core.errors import Conflict

# Constant ORDER BY clauses for the customer's bid list (REQ-BID-6). The key comes from a
# validated Literal, never from raw input; every list ends on bid_id so pages are stable.
_BID_ORDER = {
    "price": "b.amount ASC, b.eta_minutes ASC, b.bid_id ASC",
    "eta": "b.eta_minutes ASC, b.amount ASC, b.bid_id ASC",
    "rating": "wp.avg_rating DESC, wp.rating_count DESC, b.amount ASC, b.bid_id ASC",
}

_BID_WITH_WORKER = """
SELECT b.bid_id, b.job_id, b.amount, b.fee_type, b.eta_minutes, b.note, b.status, b.created_at,
       b.worker_id, u.full_name, wp.avg_rating, wp.rating_count, wp.experience_years,
       wp.availability
FROM bids b
JOIN worker_profiles wp ON wp.user_id = b.worker_id
JOIN users u ON u.user_id = b.worker_id
"""


def duplicate_bid() -> Conflict:
    return Conflict("DUPLICATE_BID", "You have already sent an offer for this job.")


async def lock_job_for_bid(conn: Conn, job_id: int, worker_id: int) -> dict | None:
    """The job a worker wants to bid on, held FOR SHARE until the bid is saved.

    FOR SHARE lets many workers bid at once but waits for an accept, cancel or decline (which
    take FOR UPDATE), so a bid can never land on a job that has just closed. Also says whether
    the worker matches the job (BR-3) and has already bid (BR-4).
    """
    cur = await conn.execute(
        """
        SELECT j.job_id, j.customer_id, j.status, j.visibility, j.target_worker_id, j.title,
               (j.city_id = (SELECT city_id FROM users WHERE user_id = %(me)s)
                AND EXISTS (SELECT 1 FROM worker_skills ws
                            WHERE ws.worker_id = %(me)s AND ws.category_id = j.category_id))
                 AS viewer_matches,
               EXISTS (SELECT 1 FROM bids b WHERE b.job_id = j.job_id AND b.worker_id = %(me)s)
                 AS has_bid
        FROM jobs j
        WHERE j.job_id = %(job_id)s
        FOR SHARE OF j
        """,
        {"me": worker_id, "job_id": job_id},
    )
    return await cur.fetchone()


async def insert_bid(
    conn: Conn,
    *,
    job_id: int,
    worker_id: int,
    amount: int,
    fee_type: str,
    eta_minutes: int,
    note: str | None,
) -> int:
    try:
        cur = await conn.execute(
            """
            INSERT INTO bids (job_id, worker_id, amount, fee_type, eta_minutes, note)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING bid_id
            """,
            (job_id, worker_id, amount, fee_type, eta_minutes, note),
        )
    except errors.UniqueViolation as exc:  # BR-4 backstop: two submits raced
        if exc.diag.constraint_name == "one_bid_per_worker":
            raise duplicate_bid() from None
        raise
    row = await cur.fetchone()
    if row is None:
        raise RuntimeError("bid insert returned no row")
    return row["bid_id"]


async def get_with_worker(conn: Conn, bid_id: int) -> dict | None:
    cur = await conn.execute(_BID_WITH_WORKER + " WHERE b.bid_id = %s", (bid_id,))
    return await cur.fetchone()


async def list_for_job(conn: Conn, job_id: int, sort: str, limit: int, offset: int) -> list[dict]:
    """Every bid on one job, in the order the customer picked (REQ-BID-5, 6)."""
    order = _BID_ORDER[sort]  # KeyError on an unknown key: a bug, never user input
    cur = await conn.execute(
        _BID_WITH_WORKER  # noqa: S608 - constant SQL; every value is a bound parameter
        + f" WHERE b.job_id = %s ORDER BY {order} LIMIT %s OFFSET %s",
        (job_id, limit, offset),
    )
    return await cur.fetchall()


async def list_by_worker(
    conn: Conn, worker_id: int, status: str | None, limit: int, offset: int
) -> list[dict]:
    """The worker's own bids with their jobs, newest first (REQ-BID-7)."""
    cur = await conn.execute(
        """
        SELECT b.bid_id, b.amount, b.fee_type, b.eta_minutes, b.note, b.status, b.created_at,
               j.job_id, j.title, j.status AS job_status, j.visibility, j.area,
               j.category_id, sc.name_en, sc.name_roman_urdu, sc.icon_key,
               j.city_id, ci.name AS city_name,
               bk.booking_id
        FROM bids b
        JOIN jobs j ON j.job_id = b.job_id
        JOIN service_categories sc ON sc.category_id = j.category_id
        JOIN cities ci ON ci.city_id = j.city_id
        LEFT JOIN bookings bk ON bk.bid_id = b.bid_id
        WHERE b.worker_id = %(me)s
          AND (%(status)s::bid_status IS NULL OR b.status = %(status)s::bid_status)
        ORDER BY b.created_at DESC, b.bid_id DESC
        LIMIT %(limit)s OFFSET %(offset)s
        """,
        {"me": worker_id, "status": status, "limit": limit, "offset": offset},
    )
    return await cur.fetchall()


async def lock_job_of_bid(conn: Conn, bid_id: int) -> dict | None:
    """Lock the job a bid belongs to (FOR UPDATE), before an accept (REQ-BOOK-4).

    Every change to a job's bids happens under this lock, so the bid read after it is current.
    """
    cur = await conn.execute(
        """
        SELECT j.job_id, j.customer_id, j.status, j.title
        FROM jobs j
        JOIN bids b ON b.job_id = j.job_id
        WHERE b.bid_id = %s
        FOR UPDATE OF j
        """,
        (bid_id,),
    )
    return await cur.fetchone()


async def get(conn: Conn, bid_id: int) -> dict | None:
    cur = await conn.execute(
        "SELECT bid_id, job_id, worker_id, amount, fee_type, status FROM bids WHERE bid_id = %s",
        (bid_id,),
    )
    return await cur.fetchone()


async def withdraw_pending(conn: Conn, job_id: int, worker_id: int) -> bool:
    """Reject the worker's pending bid on one job; False if there was none."""
    cur = await conn.execute(
        "UPDATE bids SET status = 'REJECTED' "
        "WHERE job_id = %s AND worker_id = %s AND status = 'PENDING' RETURNING bid_id",
        (job_id, worker_id),
    )
    return await cur.fetchone() is not None


async def lock_worker(conn: Conn, worker_id: int) -> bool:
    """Hold the worker's profile FOR SHARE while a bid is placed, so a city change (which
    locks it FOR UPDATE) cannot slip in between the BR-3 check and the insert."""
    cur = await conn.execute(
        "SELECT 1 FROM worker_profiles WHERE user_id = %s FOR SHARE", (worker_id,)
    )
    return await cur.fetchone() is not None


async def set_status(conn: Conn, bid_id: int, status: str) -> None:
    await conn.execute("UPDATE bids SET status = %s WHERE bid_id = %s", (status, bid_id))
