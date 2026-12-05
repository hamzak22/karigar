"""F3: GET /api/categories and GET /api/cities, for any logged-in user (REQ-CAT-3)."""

from fastapi import APIRouter, Depends, Response

from app.core.db import Database
from app.core.deps import current_user, get_db
from app.schemas.catalog import Category, City
from app.services import catalog as service

router = APIRouter(tags=["catalog"], dependencies=[Depends(current_user)])

_CACHE = "private, max-age=3600"  # catalog changes only on re-seed


@router.get("/categories", response_model=list[Category])
async def list_categories(response: Response, db: Database = Depends(get_db)) -> list[Category]:
    response.headers["Cache-Control"] = _CACHE
    return await service.list_categories(db)


@router.get("/cities", response_model=list[City])
async def list_cities(response: Response, db: Database = Depends(get_db)) -> list[City]:
    response.headers["Cache-Control"] = _CACHE
    return await service.list_cities(db)
