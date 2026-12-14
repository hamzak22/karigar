"""Help & support: requests from a user to the Karigar team.

- Any signed-in account can send a request, on either side. It may name one of the user's
  own bookings; anyone else's (or an unknown one) gets 404 `BOOKING_NOT_FOUND`, the same as
  opening it would.
- At most `MAX_UNRESOLVED` requests may be waiting at once (409 `TOO_MANY_OPEN_TICKETS`), which
  keeps the team's queue free of repeats. The user row is locked so two sends cannot both
  slip under the cap.
- Users only see their own requests; anyone else's id gets 404 `TICKET_NOT_FOUND`.
- Status and reply are set by the team in the Supabase dashboard, never through the API.
"""

from typing import Final

from app.core.db import Database
from app.core.errors import Conflict, NotFound
from app.repositories import support as repo
from app.schemas.common import Page, PageParams
from app.schemas.support import TicketIn, TicketOut
from app.services.auth import session_expired
from app.services.bookings import booking_not_found

MAX_UNRESOLVED: Final = 5


async def create(db: Database, user_id: int, data: TicketIn) -> TicketOut:
    async with db.transaction() as conn:
        if not await repo.lock_user(conn, user_id):
            raise session_expired()
        if data.booking_id is not None and not await repo.booking_party(
            conn, data.booking_id, user_id
        ):
            raise booking_not_found()
        if await repo.count_unresolved(conn, user_id) >= MAX_UNRESOLVED:
            raise Conflict(
                "TOO_MANY_OPEN_TICKETS",
                f"You already have {MAX_UNRESOLVED} requests waiting. We will answer those "
                "first; please add details to them instead of sending a new one.",
            )
        row = await repo.insert(
            conn, user_id, data.topic, data.subject, data.message, data.booking_id
        )
    return TicketOut(**row)


async def list_own(db: Database, user_id: int, params: PageParams) -> Page[TicketOut]:
    async with db.connection() as conn:
        rows = await repo.list_for_user(conn, user_id, params.size + 1, params.offset)
    return Page[TicketOut](
        items=[TicketOut(**r) for r in rows[: params.size]],
        page=params.page,
        size=params.size,
        has_more=len(rows) > params.size,
    )


async def detail(db: Database, user_id: int, ticket_id: int) -> TicketOut:
    async with db.connection() as conn:
        row = await repo.get_for_user(conn, user_id, ticket_id)
    if row is None:
        raise NotFound("TICKET_NOT_FOUND", "We could not find this request.")
    return TicketOut(**row)
