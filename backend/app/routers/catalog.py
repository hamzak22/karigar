"""F3: GET /api/categories (any signed-in user, REQ-CAT-3) and GET /api/cities (public).

Cities are public because the registration form needs them before the user has an account
(REQ-AUTH-1 asks for a city at sign-up). They are non-sensitive, read-only reference data.
"""

from fastapi import APIRouter, Depends, Response

from app.core.db import Database
from app.core.deps import current_user, get_db
from app.schemas.catalog import Category, City
from app.schemas.common import ErrorBody
from app.services import catalog as service

router = APIRouter(tags=["catalog"])

# The catalog changes only on re-seed. Cities carry no user data, so shared caches may keep
# them; categories sit behind sign-in, so only the browser may.
_PRIVATE_CACHE = "private, max-age=3600"
_PUBLIC_CACHE = "public, max-age=3600"


@router.get(
    "/categories",
    response_model=list[Category],
    dependencies=[Depends(current_user)],
    responses={401: {"model": ErrorBody, "description": "Missing, invalid or expired token"}},
)
async def list_categories(response: Response, db: Database = Depends(get_db)) -> list[Category]:
    response.headers["Cache-Control"] = _PRIVATE_CACHE
    return await service.list_categories(db)


@router.get("/cities", response_model=list[City])
async def list_cities(response: Response, db: Database = Depends(get_db)) -> list[City]:
    """All cities, for the registration form and city pickers. No sign-in needed."""
    response.headers["Cache-Control"] = _PUBLIC_CACHE
    return await service.list_cities(db)
