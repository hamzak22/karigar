"""F4 endpoints: post, my jobs, feed, detail, cancel, decline (all under /api/jobs).

Any signed-in account can act as a customer (BR-1 revised); the feed and decline are on the
worker side and need worker mode. /mine and /feed are declared before /{job_id}.
"""

from fastapi import APIRouter, Body, Depends, Path, Query, status

from app.core.db import Database
from app.core.deps import current_user, get_db, require_worker
from app.core.security import TokenClaims
from app.schemas.common import ErrorBody, Page, PageParams
from app.schemas.jobs import DeclineIn, JobIn, JobOut
from app.services import jobs as service

router = APIRouter(prefix="/jobs", tags=["jobs"])

_NOT_FOUND = {404: {"model": ErrorBody, "description": "No such job, or not visible to you"}}
_STATE = {409: {"model": ErrorBody, "description": "The job is no longer open (JOB_NOT_OPEN)"}}


@router.post(
    "",
    response_model=JobOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"model": ErrorBody, "description": "Direct target lacks the trade or is offline"},
        422: {"model": ErrorBody, "description": "Invalid field, unknown trade/city/worker"},
    },
)
async def post_job(
    data: JobIn, user: TokenClaims = Depends(current_user), db: Database = Depends(get_db)
) -> JobOut:
    """Post a public job, or a direct request to one worker (REQ-JOB-1, 2, 4)."""
    return await service.create(db, user.user_id, data)


@router.get("/mine", response_model=Page[JobOut])
async def my_jobs(
    params: PageParams = Depends(),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> Page[JobOut]:
    """The caller's own jobs, newest first, with status and bid count (REQ-JOB-7)."""
    return await service.list_own(db, user.user_id, params)


@router.get("/feed", response_model=Page[JobOut])
async def job_feed(
    params: PageParams = Depends(),
    category_id: int | None = Query(None, gt=0, description="Only this trade"),
    user: TokenClaims = Depends(require_worker),
    db: Database = Depends(get_db),
) -> Page[JobOut]:
    """Open jobs in the worker's city and trades, plus direct requests to them."""
    return await service.feed(db, user.user_id, category_id, params)


@router.get("/{job_id}", response_model=JobOut, responses=_NOT_FOUND)
async def job_detail(
    job_id: int = Path(gt=0),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> JobOut:
    """One job. The exact address shows only to its customer and, once booked, its worker."""
    return await service.detail(db, user.user_id, job_id)


@router.post("/{job_id}/cancel", response_model=JobOut, responses={**_NOT_FOUND, **_STATE})
async def cancel_job(
    job_id: int = Path(gt=0),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> JobOut:
    """Cancel your own open job; its pending bids are rejected (REQ-JOB-6)."""
    return await service.cancel(db, user.user_id, job_id)


@router.post("/{job_id}/decline", response_model=JobOut, responses={**_NOT_FOUND, **_STATE})
async def decline_job(
    job_id: int = Path(gt=0),
    data: DeclineIn | None = Body(None),
    user: TokenClaims = Depends(require_worker),
    db: Database = Depends(get_db),
) -> JobOut:
    """Decline a direct request sent to you; the customer is told (REQ-JOB-5)."""
    return await service.decline(db, user.user_id, job_id, data or DeclineIn())
