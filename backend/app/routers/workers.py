"""Worker endpoints.

F1: POST /api/workers/me turns on worker mode for any account.
F2: GET/PUT /api/workers/me, PUT /api/workers/me/skills, GET /api/workers/{worker_id}.
F9 adds GET /api/workers (search).
"""

from fastapi import APIRouter, Depends, Path, Request

from app.core.db import Database
from app.core.deps import current_user, get_db, require_worker
from app.core.security import TokenClaims
from app.schemas.auth import AuthOut
from app.schemas.common import ErrorBody
from app.schemas.workers import (
    ProfileUpdateIn,
    PublicWorkerProfileOut,
    SkillsIn,
    WorkerProfileOut,
)
from app.services import auth as auth_service
from app.services import workers as service

router = APIRouter(prefix="/workers", tags=["workers"])


@router.post("/me", response_model=AuthOut)
async def enable_worker_mode(
    request: Request,
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> AuthOut:
    """Turn on worker mode: create an empty worker profile and return a new token.

    Safe to call again: an account that is already a worker just gets a fresh token. The
    client should replace its stored token with the one returned.
    """
    return await auth_service.enable_worker_mode(db, request.app.state.settings, user.user_id)


@router.get("/me", response_model=WorkerProfileOut)
async def get_my_profile(
    user: TokenClaims = Depends(require_worker), db: Database = Depends(get_db)
) -> WorkerProfileOut:
    """The caller's own worker profile: bio, experience, availability, skills, rating."""
    return await service.get_own(db, user.user_id)


@router.put("/me", response_model=WorkerProfileOut)
async def update_my_profile(
    data: ProfileUpdateIn,
    user: TokenClaims = Depends(require_worker),
    db: Database = Depends(get_db),
) -> WorkerProfileOut:
    """Change bio, experience or availability. Send only the fields that change."""
    return await service.update_own(db, user.user_id, data)


@router.put(
    "/me/skills",
    response_model=WorkerProfileOut,
    responses={422: {"model": ErrorBody, "description": "Bad rate, repeated or unknown trade"}},
)
async def replace_my_skills(
    data: SkillsIn,
    user: TokenClaims = Depends(require_worker),
    db: Database = Depends(get_db),
) -> WorkerProfileOut:
    """Replace the whole skill list (trade + hourly rate in PKR)."""
    return await service.replace_skills(db, user.user_id, data)


@router.get(
    "/{worker_id}",
    response_model=PublicWorkerProfileOut,
    responses={404: {"model": ErrorBody, "description": "No such worker, or no skills yet"}},
)
async def get_worker(
    worker_id: int = Path(gt=0),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> PublicWorkerProfileOut:
    """A worker's public profile with their five most recent reviews. No phone number."""
    return await service.public_view(db, user.user_id, worker_id)
