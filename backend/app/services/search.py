"""F9 Worker search: find workers by trade, city, rating and availability.

Rules: REQ-SRCH-1 to 5. Only workers with at least one skill are listed (the view joins
skills). No phone numbers (BR-10). Ratings are filtered as they are shown, to one decimal
(BR-13). The caller never sees themselves, since they cannot hire themselves (BR-1 revised).
"""

from app.core.db import Database
from app.core.errors import RuleViolation
from app.repositories import catalog as catalog_repo
from app.repositories import workers as repo
from app.schemas.auth import CityOut
from app.schemas.catalog import Category
from app.schemas.common import Page, PageParams
from app.schemas.workers import SkillOut, WorkerSearchItem, WorkerSort


def _to_item(row: dict) -> WorkerSearchItem:
    return WorkerSearchItem(
        worker_id=row["worker_id"],
        full_name=row["full_name"],
        city=CityOut(city_id=row["city_id"], name=row["city_name"]),
        bio=row["bio"],
        experience_years=row["experience_years"],
        availability=row["availability"],
        avg_rating=row["avg_rating"],
        rating_count=row["rating_count"],
        hourly_rate=row["hourly_rate"],
        skills=[
            SkillOut(
                category=Category(
                    category_id=s["category_id"],
                    name_en=s["name_en"],
                    name_roman_urdu=s["name_roman_urdu"],
                    icon_key=s["icon_key"],
                ),
                hourly_rate=s["hourly_rate"],
            )
            for s in row["skills"]
        ],
    )


async def workers(
    db: Database,
    viewer_id: int,
    *,
    category_id: int | None,
    city_id: int | None,
    min_rating: float | None,
    available_only: bool,
    sort: WorkerSort,
    params: PageParams,
) -> Page[WorkerSearchItem]:
    async with db.connection() as conn:
        if category_id is not None and not await catalog_repo.existing_category_ids(
            conn, [category_id]
        ):
            raise RuleViolation(
                "UNKNOWN_CATEGORY",
                "Please choose a trade from the list.",
                fields={"category_id": "Please choose a trade from the list"},
            )
        if city_id is not None and not await catalog_repo.city_exists(conn, city_id):
            raise RuleViolation(
                "UNKNOWN_CITY",
                "Please choose a city from the list.",
                fields={"city_id": "Please choose a city from the list"},
            )
        rows = await repo.search(
            conn,
            viewer_id=viewer_id,
            category_id=category_id,
            city_id=city_id,
            min_rating=min_rating,
            available_only=available_only,
            sort=sort,
            limit=params.size + 1,
            offset=params.offset,
        )
    return Page[WorkerSearchItem](
        items=[_to_item(r) for r in rows[: params.size]],
        page=params.page,
        size=params.size,
        has_more=len(rows) > params.size,
    )
