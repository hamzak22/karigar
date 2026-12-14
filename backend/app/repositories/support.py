"""Support tickets: SQL only (NFR-MNT-1). Users only ever touch their own rows; the team
works the queue from the Supabase dashboard."""

from app.core.db import Conn

_COLUMNS = "ticket_id, topic, subject, message, booking_id, status, reply, created_at, updated_at"


async def lock_user(conn: Conn, user_id: int) -> bool:
    """Serialise one user's ticket creation, so the open-ticket cap cannot be raced.
    NO KEY UPDATE does not block foreign-key checks against the user row. False if the account
    has been deleted."""
    cur = await conn.execute(
        "SELECT 1 FROM users WHERE user_id = %s AND deleted_at IS NULL FOR NO KEY UPDATE",
        (user_id,),
    )
    return await cur.fetchone() is not None


async def count_unresolved(conn: Conn, user_id: int) -> int:
    cur = await conn.execute(
        "SELECT count(*) AS n FROM support_tickets WHERE user_id = %s AND status <> 'RESOLVED'",
        (user_id,),
    )
    row = await cur.fetchone()
    return row["n"] if row else 0


async def booking_party(conn: Conn, booking_id: int, user_id: int) -> bool:
    cur = await conn.execute(
        "SELECT 1 FROM bookings WHERE booking_id = %s AND (customer_id = %s OR worker_id = %s)",
        (booking_id, user_id, user_id),
    )
    return await cur.fetchone() is not None


async def insert(
    conn: Conn, user_id: int, topic: str, subject: str, message: str, booking_id: int | None
) -> dict:
    cur = await conn.execute(
        f"INSERT INTO support_tickets (user_id, topic, subject, message, booking_id) "  # noqa: S608 - constant column list
        f"VALUES (%s, %s, %s, %s, %s) RETURNING {_COLUMNS}",
        (user_id, topic, subject, message, booking_id),
    )
    row = await cur.fetchone()
    if row is None:
        raise RuntimeError("INSERT … RETURNING gave no row")
    return row


async def list_for_user(conn: Conn, user_id: int, limit: int, offset: int) -> list[dict]:
    """Newest first; served by support_user_idx."""
    cur = await conn.execute(
        f"SELECT {_COLUMNS} FROM support_tickets WHERE user_id = %s "  # noqa: S608 - constant column list
        "ORDER BY created_at DESC, ticket_id DESC LIMIT %s OFFSET %s",
        (user_id, limit, offset),
    )
    return await cur.fetchall()


async def get_for_user(conn: Conn, user_id: int, ticket_id: int) -> dict | None:
    cur = await conn.execute(
        f"SELECT {_COLUMNS} FROM support_tickets "  # noqa: S608 - constant column list
        "WHERE ticket_id = %s AND user_id = %s",
        (ticket_id, user_id),
    )
    return await cur.fetchone()
