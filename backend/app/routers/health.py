"""GET /api/health: public (REQ-AUTH-8 exception), used by Render and the keep-alive job."""

from fastapi import APIRouter, Depends, Response

from app import __version__
from app.core.db import Database
from app.core.deps import get_db
from app.schemas.common import Health

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Health)
async def health(response: Response, db: Database = Depends(get_db)) -> Health:
    db_ok = await db.ping()
    if not db_ok:
        response.status_code = 503
    return Health(
        status="ok" if db_ok else "degraded",
        database="ok" if db_ok else "unavailable",
        version=__version__,
    )
