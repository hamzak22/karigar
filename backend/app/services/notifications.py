"""F10 Notifications: list, unread count, mark read, mark all read (REQ-NTF-2 to 5).

Notifications are written by the other features, in the same transaction as the change they
describe (REQ-NTF-6). Here a user only ever reads or marks their own; anyone else's id gets
the same 404 as one that does not exist.
"""

from app.core.db import Database
from app.core.errors import NotFound
from app.repositories import notifications as repo
from app.schemas.common import Page, PageParams
from app.schemas.notifications import MarkedReadOut, NotificationOut, UnreadCountOut


async def list_own(
    db: Database, user_id: int, unread_only: bool, params: PageParams
) -> Page[NotificationOut]:
    async with db.connection() as conn:
        rows = await repo.list_for_user(conn, user_id, unread_only, params.size + 1, params.offset)
    return Page[NotificationOut](
        items=[NotificationOut(**r) for r in rows[: params.size]],
        page=params.page,
        size=params.size,
        has_more=len(rows) > params.size,
    )


async def unread_count(db: Database, user_id: int) -> UnreadCountOut:
    async with db.connection() as conn:
        return UnreadCountOut(unread=await repo.unread_count(conn, user_id))


async def mark_read(db: Database, user_id: int, notification_id: int) -> NotificationOut:
    """Idempotent: marking a read notification again changes nothing."""
    async with db.transaction() as conn:
        row = await repo.mark_read(conn, user_id, notification_id)
    if row is None:
        raise NotFound("NOTIFICATION_NOT_FOUND", "We could not find this notification.")
    return NotificationOut(**row)


async def mark_all_read(db: Database, user_id: int) -> MarkedReadOut:
    async with db.transaction() as conn:
        return MarkedReadOut(updated=await repo.mark_all_read(conn, user_id))
