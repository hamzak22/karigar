"""In-app notifications: SQL only. Rows are written in the same transaction as the change
they describe (REQ-NTF-6); F10 adds the read side."""

from typing import Literal

from app.core.db import Conn

RefType = Literal["JOB", "BID", "BOOKING", "REVIEW"]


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
