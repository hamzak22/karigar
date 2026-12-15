"""F7 and F8 endpoints: my bookings, one booking, status change, review.

A booking has two parties, its customer and its worker; the service decides which side the
caller is on from the booking itself, so these need only a signed-in user.
"""

from fastapi import APIRouter, Depends, Path, Query, status

from app.core.db import Database
from app.core.deps import current_user, get_db
from app.core.security import TokenClaims
from app.schemas.bookings import (
    BookingOut,
    BookingStatus,
    ReviewIn,
    ReviewOut,
    Side,
    StatusChangeIn,
)
from app.schemas.common import ErrorBody, Page, PageParams
from app.services import bookings as service
from app.services import reviews as reviews_service

router = APIRouter(prefix="/bookings", tags=["bookings"])

_NOT_FOUND = {404: {"model": ErrorBody, "description": "No such booking, or not yours"}}


@router.get("", response_model=Page[BookingOut])
async def my_bookings(
    side: Side | None = Query(None, description="Only bookings where you are this side"),
    booking_status: BookingStatus | None = Query(None, alias="status"),
    params: PageParams = Depends(),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> Page[BookingOut]:
    """Your bookings as customer and/or worker, newest first (REQ-LIFE-8)."""
    return await service.list_own(db, user.user_id, side, booking_status, params)


@router.get("/{booking_id}", response_model=BookingOut, responses=_NOT_FOUND)
async def booking_detail(
    booking_id: int = Path(gt=0),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> BookingOut:
    """One booking with the other party's phone and the job address (REQ-BOOK-6)."""
    return await service.detail(db, user.user_id, booking_id)


@router.patch(
    "/{booking_id}/status",
    response_model=BookingOut,
    responses={
        **_NOT_FOUND,
        403: {"model": ErrorBody, "description": "Your side may not make this move"},
        409: {"model": ErrorBody, "description": "Not a valid move from the current status"},
    },
)
async def change_booking_status(
    data: StatusChangeIn,
    booking_id: int = Path(gt=0),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> BookingOut:
    """Start, or mark the work done (worker); confirm it, or send it back with a reason
    (customer); cancel before that (either side, with a reason)."""
    return await service.change_status(db, user.user_id, booking_id, data)


@router.post(
    "/{booking_id}/review",
    response_model=ReviewOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        **_NOT_FOUND,
        403: {"model": ErrorBody, "description": "Only the customer can review"},
        409: {"model": ErrorBody, "description": "Not completed yet, or already reviewed"},
    },
)
async def review_booking(
    data: ReviewIn,
    booking_id: int = Path(gt=0),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> ReviewOut:
    """Rate a completed booking from 1 to 5 stars, once (REQ-REV-1 to 3)."""
    return await reviews_service.submit(db, user.user_id, booking_id, data)
