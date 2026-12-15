"""Jobs: SQL only (NFR-MNT-1). Every read is made for one viewer (`me`), so the service can
decide what that viewer may see (BR-5, BR-10, REQ-JOB-4)."""

from app.core.db import Conn

# One row per job, with what the viewer needs: names, bid count, whether the viewer has bid,
# the booking (if any) and who is booked, when the viewer saved it (F11, else null), and
# whether the viewer matches the job under BR-3.
_JOB_FOR_VIEWER = """
SELECT j.job_id, j.title, j.description, j.area, j.address_detail, j.budget, j.visibility,
       j.status, j.cancel_note, j.created_at,
       j.category_id, sc.name_en, sc.name_roman_urdu, sc.icon_key,
       j.city_id, ci.name AS city_name,
       j.customer_id, cu.full_name AS customer_name,
       j.target_worker_id, tw.full_name AS target_name,
       (SELECT count(*) FROM bids b WHERE b.job_id = j.job_id) AS bid_count,
       EXISTS (SELECT 1 FROM bids b WHERE b.job_id = j.job_id AND b.worker_id = %(me)s)
         AS has_bid,
       (SELECT b.status FROM bids b WHERE b.job_id = j.job_id AND b.worker_id = %(me)s)
         AS my_bid_status,
       bk.booking_id, bk.worker_id AS booked_worker_id,
       (SELECT sv.saved_at FROM saved_jobs sv
        WHERE sv.job_id = j.job_id AND sv.worker_id = %(me)s) AS saved_at,
       (j.city_id = me.city_id AND EXISTS (
          SELECT 1 FROM worker_skills ws
          WHERE ws.worker_id = %(me)s AND ws.category_id = j.category_id)) AS viewer_matches
FROM jobs j
JOIN service_categories sc ON sc.category_id = j.category_id
JOIN cities ci ON ci.city_id = j.city_id
JOIN users cu ON cu.user_id = j.customer_id
LEFT JOIN users tw ON tw.user_id = j.target_worker_id
LEFT JOIN bookings bk ON bk.job_id = j.job_id  -- at most one (one_booking_per_job)
CROSS JOIN (SELECT city_id FROM users WHERE user_id = %(me)s) me
"""


async def insert_job(
    conn: Conn,
    *,
    customer_id: int,
    category_id: int,
    city_id: int,
    title: str,
    description: str,
    area: str,
    address_detail: str | None,
    budget: int | None,
    visibility: str,
    target_worker_id: int | None,
) -> int:
    cur = await conn.execute(
        """
        INSERT INTO jobs (customer_id, category_id, city_id, title, description, area,
                          address_detail, budget, visibility, target_worker_id)
        VALUES (%(customer_id)s, %(category_id)s, %(city_id)s, %(title)s, %(description)s,
                %(area)s, %(address_detail)s, %(budget)s, %(visibility)s, %(target_worker_id)s)
        RETURNING job_id
        """,
        {
            "customer_id": customer_id,
            "category_id": category_id,
            "city_id": city_id,
            "title": title,
            "description": description,
            "area": area,
            "address_detail": address_detail,
            "budget": budget,
            "visibility": visibility,
            "target_worker_id": target_worker_id,
        },
    )
    row = await cur.fetchone()
    if row is None:
        raise RuntimeError("job insert returned no row")
    return row["job_id"]


async def direct_target(conn: Conn, worker_id: int, category_id: int) -> dict | None:
    """The target's availability, city and whether they hold the job's skill (BR-12).

    FOR SHARE on the profile keeps the worker from going OFFLINE or moving city until this job
    is saved (both changes lock the profile row FOR UPDATE).
    """
    cur = await conn.execute(
        """
        SELECT wp.availability, u.city_id, c.name AS city_name,
               EXISTS (SELECT 1 FROM worker_skills ws
                       WHERE ws.worker_id = wp.user_id AND ws.category_id = %s) AS has_skill
        FROM worker_profiles wp
        JOIN users u ON u.user_id = wp.user_id
        JOIN cities c ON c.city_id = u.city_id
        WHERE wp.user_id = %s
        FOR SHARE OF wp
        """,
        (category_id, worker_id),
    )
    return await cur.fetchone()


async def get_for_viewer(conn: Conn, job_id: int, me: int) -> dict | None:
    cur = await conn.execute(
        _JOB_FOR_VIEWER + " WHERE j.job_id = %(job_id)s", {"me": me, "job_id": job_id}
    )
    return await cur.fetchone()


async def list_by_customer(conn: Conn, customer_id: int, limit: int, offset: int) -> list[dict]:
    """The customer's own jobs, newest first (REQ-JOB-7)."""
    cur = await conn.execute(
        _JOB_FOR_VIEWER
        + """
        WHERE j.customer_id = %(me)s
        ORDER BY j.created_at DESC, j.job_id DESC
        LIMIT %(limit)s OFFSET %(offset)s
        """,
        {"me": customer_id, "limit": limit, "offset": offset},
    )
    return await cur.fetchall()


async def feed(
    conn: Conn, worker_id: int, category_id: int | None, limit: int, offset: int
) -> list[dict]:
    """Open jobs for a worker, newest first (REQ-JOB-3, REQ-JOB-4, BR-3).

    Public jobs in the worker's city and trades, plus direct requests addressed to them.
    Never the worker's own jobs (BR-1 revised).
    """
    cur = await conn.execute(
        _JOB_FOR_VIEWER  # noqa: S608 - constant SQL; every value is a bound parameter
        + """
        WHERE j.status = 'OPEN'
          AND j.customer_id <> %(me)s
          AND ((j.visibility = 'PUBLIC'
                AND j.city_id = me.city_id
                AND EXISTS (SELECT 1 FROM worker_skills ws
                            WHERE ws.worker_id = %(me)s AND ws.category_id = j.category_id))
               OR (j.visibility = 'DIRECT' AND j.target_worker_id = %(me)s))
          AND (%(category_id)s::int IS NULL OR j.category_id = %(category_id)s)
        ORDER BY j.created_at DESC, j.job_id DESC
        LIMIT %(limit)s OFFSET %(offset)s
        """,
        {"me": worker_id, "category_id": category_id, "limit": limit, "offset": offset},
    )
    return await cur.fetchall()


async def lock_left_behind(conn: Conn, worker_id: int, new_city_id: int) -> list[dict]:
    """Lock (FOR UPDATE, in job_id order) the open jobs outside `new_city_id` that the worker
    is involved in: direct requests to them and jobs they have a pending bid on.

    Taking the job locks first means an accept on one of these jobs either finishes before
    the move (and is then seen as a booking) or waits and finds the bid withdrawn.
    """
    cur = await conn.execute(
        """
        SELECT j.job_id, j.customer_id, j.title, j.visibility, j.target_worker_id
        FROM jobs j
        WHERE j.status = 'OPEN'
          AND j.city_id <> %(city)s
          AND (j.target_worker_id = %(me)s
               OR EXISTS (SELECT 1 FROM bids b WHERE b.job_id = j.job_id
                          AND b.worker_id = %(me)s AND b.status = 'PENDING'))
        ORDER BY j.job_id
        FOR UPDATE OF j
        """,
        {"me": worker_id, "city": new_city_id},
    )
    return await cur.fetchall()


async def lock_open_with(conn: Conn, user_id: int) -> list[dict]:
    """Lock (FOR UPDATE, in job_id order) every open job the user is part of: their own, direct
    requests to them and jobs they have a pending bid on."""
    cur = await conn.execute(
        """
        SELECT j.job_id, j.customer_id, j.title, j.target_worker_id
        FROM jobs j
        WHERE j.status = 'OPEN'
          AND (j.customer_id = %(me)s OR j.target_worker_id = %(me)s
               OR EXISTS (SELECT 1 FROM bids b WHERE b.job_id = j.job_id
                          AND b.worker_id = %(me)s AND b.status = 'PENDING'))
        ORDER BY j.job_id
        FOR UPDATE OF j
        """,
        {"me": user_id},
    )
    return await cur.fetchall()


async def set_status(conn: Conn, job_id: int, status: str) -> None:
    await conn.execute("UPDATE jobs SET status = %s WHERE job_id = %s", (status, job_id))


async def lock(conn: Conn, job_id: int) -> dict | None:
    """Lock a job before changing its status, so two changes cannot interleave."""
    cur = await conn.execute(
        "SELECT job_id, customer_id, status, visibility, target_worker_id, title "
        "FROM jobs WHERE job_id = %s FOR UPDATE",
        (job_id,),
    )
    return await cur.fetchone()


async def set_cancelled(conn: Conn, job_id: int, note: str | None) -> None:
    await conn.execute(
        "UPDATE jobs SET status = 'CANCELLED', cancel_note = %s WHERE job_id = %s",
        (note, job_id),
    )


async def reject_pending_bids(conn: Conn, job_id: int) -> list[int]:
    """Reject every PENDING bid on the job; return the workers whose bids were rejected."""
    cur = await conn.execute(
        "UPDATE bids SET status = 'REJECTED' WHERE job_id = %s AND status = 'PENDING' "
        "RETURNING worker_id",
        (job_id,),
    )
    return [row["worker_id"] for row in await cur.fetchall()]


async def list_saved(conn: Conn, worker_id: int, limit: int, offset: int) -> list[dict]:
    """The jobs a worker saved, most recently saved first, whatever their status (F11)."""
    cur = await conn.execute(
        _JOB_FOR_VIEWER  # noqa: S608 - constant SQL; every value is a bound parameter
        + """
        WHERE j.job_id IN (SELECT job_id FROM saved_jobs WHERE worker_id = %(me)s)
        ORDER BY saved_at DESC, j.job_id DESC
        LIMIT %(limit)s OFFSET %(offset)s
        """,
        {"me": worker_id, "limit": limit, "offset": offset},
    )
    return await cur.fetchall()
