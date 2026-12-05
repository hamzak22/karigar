"""F2 Worker profile and skills: own profile, edits, skill list, public profile.

Rules: REQ-PROF-1 to 7, BR-10 (no phone on a profile), BR-13 (rating to one decimal),
BR-3 / BR-12 (a worker serves one city; `leave_city` closes what a move leaves behind).
Only the owner can change a profile: every write is on the caller's own id (REQ-PROF-7).
"""

from app.core.db import Conn, Database
from app.core.errors import Conflict, Forbidden, NotFound, RuleViolation
from app.repositories import bids as bids_repo
from app.repositories import bookings as bookings_repo
from app.repositories import catalog as catalog_repo
from app.repositories import jobs as jobs_repo
from app.repositories import notifications as notify
from app.repositories import workers as repo
from app.schemas.auth import CityOut
from app.schemas.catalog import Category
from app.schemas.workers import (
    ProfileUpdateIn,
    PublicWorkerProfileOut,
    ReviewOut,
    SkillOut,
    SkillsIn,
    WorkerProfileOut,
)
from app.services import notification_templates as tpl


def _not_a_worker() -> Forbidden:
    # The token said "worker" but the profile is gone (e.g. account removed meanwhile).
    return Forbidden("NOT_A_WORKER", "Turn on worker mode in your account to use this.")


async def _load(conn: Conn, worker_id: int) -> WorkerProfileOut | None:
    row = await repo.get_profile(conn, worker_id)
    if row is None:
        return None
    skills = [
        SkillOut(
            category=Category(
                category_id=s["category_id"],
                name_en=s["name_en"],
                name_roman_urdu=s["name_roman_urdu"],
                icon_key=s["icon_key"],
            ),
            hourly_rate=s["hourly_rate"],
        )
        for s in await repo.list_skills(conn, worker_id)
    ]
    return WorkerProfileOut(
        worker_id=row["worker_id"],
        full_name=row["full_name"],
        city=CityOut(city_id=row["city_id"], name=row["city_name"]),
        bio=row["bio"],
        experience_years=row["experience_years"],
        availability=row["availability"],
        avg_rating=row["avg_rating"],
        rating_count=row["rating_count"],
        skills=skills,
    )


async def get_own(db: Database, worker_id: int) -> WorkerProfileOut:
    async with db.connection() as conn:
        profile = await _load(conn, worker_id)
    if profile is None:
        raise _not_a_worker()
    return profile


async def update_own(db: Database, worker_id: int, data: ProfileUpdateIn) -> WorkerProfileOut:
    """Bio, experience and availability (REQ-PROF-1, 2). Availability applies at once to
    search and to who can receive direct requests (BR-12). City is an account setting:
    PATCH /api/auth/me."""
    changes = data.model_dump(exclude_none=True)
    async with db.transaction() as conn:
        if not await repo.lock_profile(conn, worker_id):
            raise _not_a_worker()
        await repo.update_profile(conn, worker_id, changes)
        profile = await _load(conn, worker_id)
    if profile is None:  # locked in this transaction, cannot vanish
        raise RuntimeError("worker profile vanished during the request")
    return profile


MOVED_NOTE = "The worker has moved to another city."


async def leave_city(conn: Conn, worker_id: int, new_city_id: int) -> None:
    """Close what a worker leaves open when they move to `new_city_id` (BR-3, BR-12).

    The caller holds the worker's profile FOR UPDATE, which waits for any bid or direct
    request being placed for this worker (both hold it FOR SHARE), and sets the new city after.
    - An active booking in another city blocks the move (409 ACTIVE_BOOKINGS).
    - Pending bids on open jobs elsewhere are withdrawn, and each customer is told.
    - Open direct requests elsewhere are declined, as if by the worker, and the customer told.
    """
    left_behind = await jobs_repo.lock_left_behind(conn, worker_id, new_city_id)
    busy_in = await bookings_repo.active_outside_city(conn, worker_id, new_city_id)
    if busy_in is not None:
        raise Conflict(
            "ACTIVE_BOOKINGS",
            f"Finish or cancel your bookings in {busy_in} before you change your city.",
            fields={"city_id": "You have active bookings in your current city"},
        )
    for job in left_behind:
        if job["visibility"] == "DIRECT" and job["target_worker_id"] == worker_id:
            await jobs_repo.set_cancelled(conn, job["job_id"], MOVED_NOTE)
            await jobs_repo.reject_pending_bids(conn, job["job_id"])
            type_, message = tpl.DIRECT_DECLINED, tpl.direct_declined_moved(job["title"])
        elif await bids_repo.withdraw_pending(conn, job["job_id"], worker_id):
            type_, message = tpl.BID_WITHDRAWN, tpl.bid_withdrawn_moved(job["title"])
        else:  # nothing of theirs is left on this job
            continue
        await notify.add(conn, job["customer_id"], type_, message, "JOB", job["job_id"])


async def replace_skills(db: Database, worker_id: int, data: SkillsIn) -> WorkerProfileOut:
    """Replace the whole skill list in one transaction (REQ-PROF-3, 4).

    A worker becomes searchable, and can receive jobs, once they have at least one skill.
    """
    wanted = [s.category_id for s in data.skills]
    async with db.transaction() as conn:
        if not await repo.lock_profile(conn, worker_id):
            raise _not_a_worker()
        unknown = set(wanted) - await catalog_repo.existing_category_ids(conn, wanted)
        if unknown:
            raise RuleViolation(
                "UNKNOWN_CATEGORY",
                "Please choose trades from the list.",
                fields={"skills": "Please choose trades from the list"},
            )
        await repo.replace_skills(
            conn, worker_id, [(s.category_id, s.hourly_rate) for s in data.skills]
        )
        profile = await _load(conn, worker_id)
    if profile is None:
        raise RuntimeError("worker profile vanished during the request")
    return profile


async def public_view(db: Database, viewer_id: int, worker_id: int) -> PublicWorkerProfileOut:
    """Any signed-in user can view a worker who has at least one skill (REQ-PROF-6).

    The owner can always see their own, so they can preview it before adding skills.
    """
    async with db.connection() as conn:
        profile = await _load(conn, worker_id)
        visible = profile is not None and (profile.skills or viewer_id == worker_id)
        if not visible or profile is None:
            raise NotFound("WORKER_NOT_FOUND", "We could not find this worker.")
        reviews = [ReviewOut(**r) for r in await repo.recent_reviews(conn, worker_id)]
    return PublicWorkerProfileOut(**profile.model_dump(), recent_reviews=reviews)
