"""F5 and F6 endpoints: submit a bid, a job's bids, my bids, accept a bid.

POST /api/jobs/{job_id}/bids and GET /api/bids/mine are on the worker side (worker mode).
GET /api/jobs/{job_id}/bids and POST /api/bids/{bid_id}/accept are the customer's; any
account can be a customer (BR-1 revised), and ownership is checked in the service.
"""

from fastapi import APIRouter, Depends, Path, Query, status

from app.core.db import Database
from app.core.deps import current_user, get_db, require_worker
from app.core.security import TokenClaims
from app.schemas.bids import BidIn, BidOut, BidSort, BidStatus, MyBidOut
from app.schemas.bookings import BookingOut
from app.schemas.common import ErrorBody, Page, PageParams
from app.services import bids as service
from app.services import bookings as bookings_service

router = APIRouter(tags=["bids"])


@router.post(
    "/jobs/{job_id}/bids",
    response_model=BidOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        403: {"model": ErrorBody, "description": "Not in the job's city/trade (NOT_MATCHED)"},
        404: {"model": ErrorBody, "description": "No such job, or not visible to you"},
        409: {"model": ErrorBody, "description": "JOB_NOT_OPEN or DUPLICATE_BID"},
        422: {"model": ErrorBody, "description": "Invalid field, or your own job (OWN_JOB)"},
    },
)
async def submit_bid(
    data: BidIn,
    job_id: int = Path(gt=0),
    user: TokenClaims = Depends(require_worker),
    db: Database = Depends(get_db),
) -> BidOut:
    """Send an offer: amount (PKR), flat or hourly fee, arrival time, optional note."""
    return await service.submit(db, user.user_id, job_id, data)


@router.get(
    "/jobs/{job_id}/bids",
    response_model=Page[BidOut],
    responses={
        403: {"model": ErrorBody, "description": "Not your job (NOT_OWNER)"},
        404: {"model": ErrorBody, "description": "No such job, or not visible to you"},
    },
)
async def job_bids(
    job_id: int = Path(gt=0),
    sort: BidSort = Query("price", description="price (low first), eta (soonest), rating"),
    params: PageParams = Depends(),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> Page[BidOut]:
    """The offers on your own job, with each worker's rating (REQ-BID-5, 6)."""
    return await service.list_for_job(db, user.user_id, job_id, sort, params)


@router.get("/bids/mine", response_model=Page[MyBidOut])
async def my_bids(
    bid_status: BidStatus | None = Query(None, alias="status", description="Only this status"),
    params: PageParams = Depends(),
    user: TokenClaims = Depends(require_worker),
    db: Database = Depends(get_db),
) -> Page[MyBidOut]:
    """Your offers with their status and job, newest first (REQ-BID-7)."""
    return await service.list_own(db, user.user_id, bid_status, params)


@router.post(
    "/bids/{bid_id}/accept",
    response_model=BookingOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        403: {"model": ErrorBody, "description": "Not your job (NOT_OWNER)"},
        404: {"model": ErrorBody, "description": "No such offer (BID_NOT_FOUND)"},
        409: {"model": ErrorBody, "description": "JOB_NOT_OPEN or BID_NOT_PENDING"},
    },
)
async def accept_bid(
    bid_id: int = Path(gt=0),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> BookingOut:
    """Accept one offer on your open job: it becomes a booking, the other offers are
    declined, and both of you can now see each other's phone and the address."""
    return await bookings_service.accept_bid(db, user.user_id, bid_id)
