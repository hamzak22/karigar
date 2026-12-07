"""F10 endpoints: the caller's notifications (all under /api/notifications).

Notifications belong to the account, not to a side: both Hire and Work see the same list.
/unread-count and /read-all are declared before /{notification_id}.
"""

from fastapi import APIRouter, Depends, Path, Query

from app.core.db import Database
from app.core.deps import current_user, get_db
from app.core.security import TokenClaims
from app.schemas.common import ErrorBody, Page, PageParams
from app.schemas.notifications import MarkedReadOut, NotificationOut, UnreadCountOut
from app.services import notifications as service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=Page[NotificationOut])
async def list_notifications(
    params: PageParams = Depends(),
    unread_only: bool = Query(False, description="Only notifications not read yet"),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> Page[NotificationOut]:
    """The caller's notifications, newest first (REQ-NTF-2, 3)."""
    return await service.list_own(db, user.user_id, unread_only, params)


@router.get("/unread-count", response_model=UnreadCountOut)
async def unread_count(
    user: TokenClaims = Depends(current_user), db: Database = Depends(get_db)
) -> UnreadCountOut:
    """How many are unread, for the bell badge. Clients poll it every 30 s (TBD-3)."""
    return await service.unread_count(db, user.user_id)


@router.post("/read-all", response_model=MarkedReadOut)
async def mark_all_read(
    user: TokenClaims = Depends(current_user), db: Database = Depends(get_db)
) -> MarkedReadOut:
    """Mark every notification of the caller read (REQ-NTF-5)."""
    return await service.mark_all_read(db, user.user_id)


@router.post(
    "/{notification_id}/read",
    response_model=NotificationOut,
    responses={404: {"model": ErrorBody, "description": "No such notification of yours"}},
)
async def mark_read(
    notification_id: int = Path(gt=0),
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> NotificationOut:
    """Mark one notification read (REQ-NTF-5). Safe to repeat."""
    return await service.mark_read(db, user.user_id, notification_id)
