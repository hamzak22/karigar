"""F11 endpoints: a worker's saved jobs (all under /api/saved-jobs, worker mode)."""

from fastapi import APIRouter, Depends, Path, Response, status

from app.core.db import Database
from app.core.deps import get_db, require_worker
from app.core.security import TokenClaims
from app.schemas.common import ErrorBody, Page, PageParams
from app.schemas.jobs import SavedJobOut
from app.services import saved_jobs as service

router = APIRouter(prefix="/saved-jobs", tags=["saved jobs"])


@router.get("", response_model=Page[SavedJobOut])
async def list_saved(
    params: PageParams = Depends(),
    user: TokenClaims = Depends(require_worker),
    db: Database = Depends(get_db),
) -> Page[SavedJobOut]:
    """Saved jobs, most recently saved first; closed ones are flagged (REQ-SAVE-3, 4)."""
    return await service.list_own(db, user.user_id, params)


@router.put(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={
        404: {"model": ErrorBody, "description": "No such job, or not visible to you"},
        409: {"model": ErrorBody, "description": "The job is no longer open (JOB_NOT_OPEN)"},
        422: {"model": ErrorBody, "description": "Your own job (OWN_JOB)"},
    },
)
async def save_job(
    job_id: int = Path(gt=0),
    user: TokenClaims = Depends(require_worker),
    db: Database = Depends(get_db),
) -> Response:
    """Save a job from the feed (REQ-SAVE-1). Saving it again changes nothing (REQ-SAVE-2)."""
    await service.save(db, user.user_id, job_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def unsave_job(
    job_id: int = Path(gt=0),
    user: TokenClaims = Depends(require_worker),
    db: Database = Depends(get_db),
) -> Response:
    """Remove a job from the saved list (REQ-SAVE-5). Fine if it was not saved."""
    await service.unsave(db, user.user_id, job_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
