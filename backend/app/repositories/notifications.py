"""In-app notifications: SQL only. Rows are written in the same transaction as the change
they describe (REQ-NTF-6). The read side (F10) only ever touches the caller's own rows."""

from typing import Literal

from app.core.db import Conn

RefType = Literal["JOB", "BID", "BOOKING", "REVIEW", "TICKET"]


def _fit(message: str) -> str:
    return message if len(message) <= 200 else message[:199] + "…"


async def add(
    conn: Conn, user_id: int, type_: str, message: str, ref_type: RefType, ref_id: int
) -> None:
    await conn.execute(
        "INSERT INTO notifications (user_id, type, message, ref_type, ref_id) "
        "VALUES (%s, %s, %s, %s, %s)",
        (user_id, type_, _fit(message), ref_type, ref_id),
    )


async def add_many(
    conn: Conn, user_ids: list[int], type_: str, message: str, ref_type: RefType, ref_id: int
) -> None:
    if not user_ids:
        return
    async with conn.cursor() as cur:
        await cur.executemany(
            "INSERT INTO notifications (user_id, type, message, ref_type, ref_id) "
            "VALUES (%s, %s, %s, %s, %s)",
            [(uid, type_, _fit(message), ref_type, ref_id) for uid in user_ids],
        )


_COLUMNS = "notification_id, type, message, ref_type, ref_id, is_read, created_at"


async def list_for_user(
    conn: Conn, user_id: int, unread_only: bool, limit: int, offset: int
) -> list[dict]:
    """Newest first (REQ-NTF-3); served by notif_user_idx."""
    cur = await conn.execute(
        f"SELECT {_COLUMNS} FROM notifications "  # noqa: S608 - constant column list
        "WHERE user_id = %s AND (NOT %s OR NOT is_read) "
        "ORDER BY created_at DESC, notification_id DESC LIMIT %s OFFSET %s",
        (user_id, unread_only, limit, offset),
    )
    return await cur.fetchall()


async def unread_count(conn: Conn, user_id: int) -> int:
    """Polled by every client (TBD-3): the partial index notif_unread_idx keeps it cheap."""
    cur = await conn.execute(
        "SELECT count(*) AS n FROM notifications WHERE user_id = %s AND NOT is_read",
        (user_id,),
    )
    row = await cur.fetchone()
    return row["n"] if row else 0


async def mark_read(conn: Conn, user_id: int, notification_id: int) -> dict | None:
    """Mark one of the user's notifications read; None when it is not theirs or not there."""
    cur = await conn.execute(
        f"UPDATE notifications SET is_read = true "  # noqa: S608 - constant column list
        f"WHERE notification_id = %s AND user_id = %s RETURNING {_COLUMNS}",
        (notification_id, user_id),
    )
    return await cur.fetchone()


async def mark_all_read(conn: Conn, user_id: int) -> int:
    cur = await conn.execute(
        "UPDATE notifications SET is_read = true WHERE user_id = %s AND NOT is_read",
        (user_id,),
    )
    return cur.rowcount
