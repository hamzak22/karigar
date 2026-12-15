"""Bookings: SQL only (NFR-MNT-1). Reads return everything one party needs to see, including
the other party's phone and the job address, which only the two parties ever receive (BR-10)."""

from datetime import timedelta

from psycopg import errors

from app.core.db import Conn
from app.core.errors import Conflict

_BOOKING = """
SELECT bk.booking_id, bk.status, bk.agreed_price, bk.fee_type, bk.created_at, bk.started_at,
       bk.done_at, bk.not_done_reason, bk.completed_at,
       bk.cancelled_at, bk.cancelled_by, bk.cancel_reason,
       bk.customer_id, cu.full_name AS customer_name, cu.phone AS customer_phone,
       bk.worker_id, wu.full_name AS worker_name, wu.phone AS worker_phone,
       j.job_id, j.title, j.description, j.area, j.address_detail,
       j.category_id, sc.name_en, sc.name_roman_urdu, sc.icon_key,
       j.city_id, ci.name AS city_name,
       r.review_id, r.rating, r.comment, r.created_at AS reviewed_at
FROM bookings bk
JOIN jobs j ON j.job_id = bk.job_id
JOIN service_categories sc ON sc.category_id = j.category_id
JOIN cities ci ON ci.city_id = j.city_id
JOIN users cu ON cu.user_id = bk.customer_id
JOIN users wu ON wu.user_id = bk.worker_id
LEFT JOIN reviews r ON r.booking_id = bk.booking_id
"""

# Neither finished nor cancelled: someone is still counting on it.
_ACTIVE = "('SCHEDULED', 'IN_PROGRESS', 'AWAITING_CONFIRMATION')"


async def insert_booking(
    conn: Conn,
    *,
    job_id: int,
    bid_id: int,
    customer_id: int,
    worker_id: int,
    agreed_price: int,
    fee_type: str,
) -> int:
    """A SCHEDULED booking at the bid's price (REQ-BOOK-2)."""
    try:
        cur = await conn.execute(
            """
            INSERT INTO bookings (job_id, bid_id, customer_id, worker_id, agreed_price, fee_type)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING booking_id
            """,
            (job_id, bid_id, customer_id, worker_id, agreed_price, fee_type),
        )
    except errors.UniqueViolation as exc:  # BR-6 backstop; the job lock makes this unreachable
        if exc.diag.constraint_name in ("one_booking_per_job", "one_booking_per_bid"):
            raise Conflict("JOB_NOT_OPEN", "This job is no longer open.") from None
        raise
    row = await cur.fetchone()
    if row is None:
        raise RuntimeError("booking insert returned no row")
    return row["booking_id"]


async def get(conn: Conn, booking_id: int) -> dict | None:
    cur = await conn.execute(_BOOKING + " WHERE bk.booking_id = %s", (booking_id,))
    return await cur.fetchone()


async def list_for_user(
    conn: Conn, user_id: int, side: str | None, status: str | None, limit: int, offset: int
) -> list[dict]:
    """The user's bookings on either side (or one side), newest first (REQ-LIFE-8)."""
    cur = await conn.execute(
        _BOOKING  # noqa: S608 - constant SQL; every value is a bound parameter
        + """
        WHERE ((%(side)s::text IS NULL AND (bk.customer_id = %(me)s OR bk.worker_id = %(me)s))
               OR (%(side)s::text = 'CUSTOMER' AND bk.customer_id = %(me)s)
               OR (%(side)s::text = 'WORKER' AND bk.worker_id = %(me)s))
          AND (%(status)s::booking_status IS NULL OR bk.status = %(status)s::booking_status)
        ORDER BY bk.created_at DESC, bk.booking_id DESC
        LIMIT %(limit)s OFFSET %(offset)s
        """,
        {"me": user_id, "side": side, "status": status, "limit": limit, "offset": offset},
    )
    return await cur.fetchall()


async def active_outside_city(conn: Conn, worker_id: int, city_id: int) -> str | None:
    """The city of one of the worker's active bookings outside `city_id`,
    or None if there is none."""
    cur = await conn.execute(
        f"""
        SELECT c.name
        FROM bookings bk
        JOIN jobs j ON j.job_id = bk.job_id
        JOIN cities c ON c.city_id = j.city_id
        WHERE bk.worker_id = %s AND bk.status IN {_ACTIVE}
          AND j.city_id <> %s
        LIMIT 1
        """,  # noqa: S608 - constant SQL
        (worker_id, city_id),
    )
    row = await cur.fetchone()
    return row["name"] if row else None


async def count_active(conn: Conn, user_id: int) -> int:
    """The user's active bookings, on either side."""
    cur = await conn.execute(
        f"""
        SELECT count(*) AS n FROM bookings
        WHERE (customer_id = %(me)s OR worker_id = %(me)s) AND status IN {_ACTIVE}
        """,  # noqa: S608 - constant SQL
        {"me": user_id},
    )
    row = await cur.fetchone()
    return row["n"] if row else 0


async def lock(conn: Conn, booking_id: int) -> dict | None:
    """Lock a booking before changing it, so two changes cannot interleave (REQ-LIFE-5)."""
    cur = await conn.execute(
        """
        SELECT bk.booking_id, bk.job_id, bk.customer_id, bk.worker_id, bk.status, j.title
        FROM bookings bk
        JOIN jobs j ON j.job_id = bk.job_id
        WHERE bk.booking_id = %s
        FOR UPDATE OF bk
        """,
        (booking_id,),
    )
    return await cur.fetchone()


async def change_status(
    conn: Conn,
    booking_id: int,
    from_status: str,
    to_status: str,
    *,
    cancelled_by: int | None = None,
    reason: str | None = None,
) -> bool:
    """Move a booking from one status to the next and stamp the time (REQ-LIFE-1 to 7).

    Sending work back keeps the first start time, and so does reopening a completed booking.
    The `status = from_status` guard makes a stale change update nothing (returns False).
    """
    cur = await conn.execute(
        """
        UPDATE bookings
        SET status        = %(to)s::booking_status,
            started_at    = CASE WHEN %(start)s THEN now() ELSE started_at END,
            done_at       = CASE WHEN %(done)s THEN now() WHEN %(back)s THEN NULL
                                 ELSE done_at END,
            not_done_reason = CASE WHEN %(back)s THEN %(reason)s::text
                                   ELSE not_done_reason END,
            completed_at  = CASE WHEN %(complete)s THEN now() WHEN %(back)s THEN NULL
                                 ELSE completed_at END,
            cancelled_at  = CASE WHEN %(cancel)s THEN now() ELSE cancelled_at END,
            cancelled_by  = CASE WHEN %(cancel)s THEN %(by)s::bigint ELSE cancelled_by END,
            cancel_reason = CASE WHEN %(cancel)s THEN %(reason)s::text ELSE cancel_reason END
        WHERE booking_id = %(id)s AND status = %(from)s::booking_status
        RETURNING booking_id
        """,
        {
            "id": booking_id,
            "from": from_status,
            "to": to_status,
            "start": from_status == "SCHEDULED" and to_status == "IN_PROGRESS",
            "back": from_status != "SCHEDULED" and to_status == "IN_PROGRESS",
            "done": to_status == "AWAITING_CONFIRMATION",
            "complete": to_status == "COMPLETED",
            "cancel": to_status == "CANCELLED",
            "by": cancelled_by,
            "reason": reason,
        },
    )
    return await cur.fetchone() is not None


async def complete_overdue(conn: Conn, waited: timedelta, limit: int) -> list[dict]:
    """Complete bookings marked done at least `waited` ago, skipping any being changed now."""
    cur = await conn.execute(
        """
        UPDATE bookings bk
        SET status = 'COMPLETED', completed_at = now()
        FROM jobs j
        WHERE j.job_id = bk.job_id AND bk.booking_id IN (
            SELECT booking_id FROM bookings
            WHERE status = 'AWAITING_CONFIRMATION' AND done_at <= now() - %s
            ORDER BY done_at
            LIMIT %s
            FOR UPDATE SKIP LOCKED)
        RETURNING bk.booking_id, bk.job_id, bk.customer_id, bk.worker_id, j.title
        """,
        (waited, limit),
    )
    return await cur.fetchall()
