"""Help & support endpoints: the caller's requests to the team (all under /api/support).

Requests belong to the account, not to a side: Hire and Work see the same list.
"""

from fastapi import APIRouter, Depends, Path, status

from app.core.db import Database
from app.core.deps import current_user, get_db
from app.core.security import TokenClaims
from app.schemas.common import ErrorBody, Page, PageParams
from app.schemas.support import TicketIn, TicketOut
from app.services import support as service

router = APIRouter(prefix="/support", tags=["support"])


@router.post(
    "/tickets",
    status_code=status.HTTP_201_CREATED,
    response_model=TicketOut,
    responses={
        404: {"model": ErrorBody, "description": "The booking is not one of yours"},
        409: {"model": ErrorBody, "description": "Too many requests waiting"},
    },
)
async def create_ticket(
    data: TicketIn,
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> TicketOut:
    """Send a request to the Karigar team, optionally about one of your bookings."""
    return await service.create(db, user.user_id, data)


@router.get("/tickets", response_model=Page[TicketOut])
async def list_tickets(
    params: PageParams = Depends(),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> Page[TicketOut]:
    """The caller's requests, newest first, with the team's reply where there is one."""
    return await service.list_own(db, user.user_id, params)


@router.get(
    "/tickets/{ticket_id}",
    response_model=TicketOut,
    responses={404: {"model": ErrorBody, "description": "No such request of yours"}},
)
async def get_ticket(
    ticket_id: int = Path(gt=0),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> TicketOut:
    """One of the caller's requests."""
    return await service.detail(db, user.user_id, ticket_id)
