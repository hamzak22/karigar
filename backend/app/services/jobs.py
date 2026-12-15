"""F4 Public and direct job posting: post, my jobs, detail, cancel, feed, decline.

Rules: REQ-JOB-1 to 10, BR-3 (who sees a public job), BR-5 (bids private), BR-10 (address
hidden until booked), BR-12 (direct target has the skill, is in the job's city and is not
OFFLINE), BR-1 revised
(any account may post; nobody deals with themselves).
"""

from app.core.db import Database
from app.core.errors import Conflict, Forbidden, NotFound, RuleViolation
from app.repositories import catalog as catalog_repo
from app.repositories import jobs as repo
from app.repositories import notifications as notify
from app.repositories import users as users_repo
from app.schemas.auth import CityOut
from app.schemas.catalog import Category
from app.schemas.common import Page, PageParams
from app.schemas.jobs import DeclineIn, JobIn, JobOut, PersonOut
from app.services import notification_templates as tpl
from app.services.auth import session_expired

DECLINED_NOTE = "The worker declined this request."


def job_not_found() -> NotFound:
    return NotFound("JOB_NOT_FOUND", "We could not find this job.")


def not_open() -> Conflict:
    return Conflict("JOB_NOT_OPEN", "This job is no longer open.")


def can_see(row: dict, me: int) -> bool:
    """Who may open a job (REQ-JOB-3, REQ-JOB-4, BR-5)."""
    if row["customer_id"] == me:
        return True
    if row["visibility"] == "DIRECT":
        return row["target_worker_id"] == me
    # Public: matching workers while it is open; anyone who bid or was booked, always.
    return bool(
        (row["status"] == "OPEN" and row["viewer_matches"])
        or row["has_bid"]
        or row["booked_worker_id"] == me
    )


def to_out(row: dict, me: int) -> JobOut:
    is_owner = row["customer_id"] == me
    address_visible = is_owner or row["booked_worker_id"] == me  # BR-10, REQ-JOB-9
    target = (
        PersonOut(user_id=row["target_worker_id"], full_name=row["target_name"])
        if row["target_worker_id"] is not None
        else None
    )
    return JobOut(
        job_id=row["job_id"],
        title=row["title"],
        description=row["description"],
        category=Category(
            category_id=row["category_id"],
            name_en=row["name_en"],
            name_roman_urdu=row["name_roman_urdu"],
            icon_key=row["icon_key"],
        ),
        city=CityOut(city_id=row["city_id"], name=row["city_name"]),
        area=row["area"],
        address_detail=row["address_detail"] if address_visible else None,
        budget=row["budget"],
        visibility=row["visibility"],
        status=row["status"],
        cancel_note=row["cancel_note"],
        created_at=row["created_at"],
        customer=PersonOut(user_id=row["customer_id"], full_name=row["customer_name"]),
        target_worker=target,
        is_owner=is_owner,
        bid_count=row["bid_count"] if is_owner else None,
        has_bid=row["has_bid"],
        my_bid_status=row["my_bid_status"],
        booking_id=row["booking_id"] if (is_owner or row["booked_worker_id"] == me) else None,
        is_saved=row["saved_at"] is not None,
    )


def _page(rows: list[dict], params: PageParams, me: int) -> Page[JobOut]:
    has_more = len(rows) > params.size
    return Page[JobOut](
        items=[to_out(r, me) for r in rows[: params.size]],
        page=params.page,
        size=params.size,
        has_more=has_more,
    )


async def create(db: Database, customer_id: int, data: JobIn) -> JobOut:
    """Store the job as OPEN (REQ-JOB-1, 2); a direct request also notifies its target."""
    async with db.transaction() as conn:
        if not await users_repo.hold_active(conn, customer_id):
            raise session_expired()
        if not await catalog_repo.existing_category_ids(conn, [data.category_id]):
            raise RuleViolation(
                "UNKNOWN_CATEGORY",
                "Please choose a trade from the list.",
                fields={"category_id": "Please choose a trade from the list"},
            )
        if not await catalog_repo.city_exists(conn, data.city_id):
            raise RuleViolation(
                "UNKNOWN_CITY",
                "Please choose a city from the list.",
                fields={"city_id": "Please choose a city from the list"},
            )
        if data.visibility == "DIRECT":
            await _check_direct_target(conn, customer_id, data)

        job_id = await repo.insert_job(
            conn,
            customer_id=customer_id,
            category_id=data.category_id,
            city_id=data.city_id,
            title=data.title,
            description=data.description,
            area=data.area,
            address_detail=data.address_detail,
            budget=data.budget,
            visibility=data.visibility,
            target_worker_id=data.target_worker_id,
        )
        if data.target_worker_id is not None:
            await notify.add(
                conn,
                data.target_worker_id,
                tpl.DIRECT_REQUEST,
                tpl.direct_request(data.title),
                "JOB",
                job_id,
            )
        row = await repo.get_for_viewer(conn, job_id, customer_id)

    if row is None:  # written in this transaction
        raise RuntimeError("job vanished during the request")
    return to_out(row, customer_id)


async def _check_direct_target(conn, customer_id: int, data: JobIn) -> None:  # type: ignore[no-untyped-def]
    field = "target_worker_id"
    if data.target_worker_id == customer_id:
        raise RuleViolation(
            "OWN_ACCOUNT",
            "You cannot send a job request to yourself.",
            fields={field: "You cannot send a job request to yourself"},
        )
    target = await repo.direct_target(conn, data.target_worker_id or 0, data.category_id)
    if target is None:
        raise RuleViolation(
            "UNKNOWN_WORKER",
            "We could not find this worker.",
            fields={field: "We could not find this worker"},
        )
    if not target["has_skill"]:
        raise Conflict(
            "TARGET_UNAVAILABLE",
            "This worker does not offer this trade. Choose another worker or post publicly.",
            fields={field: "This worker does not offer this trade"},
        )
    if target["city_id"] != data.city_id:  # local services: same city only
        raise Conflict(
            "TARGET_UNAVAILABLE",
            f"This worker works in {target['city_name']}, not in this job's city. "
            "Choose another worker or post publicly.",
            fields={field: f"This worker works in {target['city_name']}"},
        )
    if target["availability"] == "OFFLINE":
        raise Conflict(
            "TARGET_UNAVAILABLE",
            "This worker is offline right now. Choose another worker or post publicly.",
            fields={field: "This worker is offline right now"},
        )


async def list_own(db: Database, customer_id: int, params: PageParams) -> Page[JobOut]:
    """The caller's jobs, newest first, with status and bid count (REQ-JOB-7)."""
    async with db.connection() as conn:
        rows = await repo.list_by_customer(conn, customer_id, params.size + 1, params.offset)
    return _page(rows, params, customer_id)


async def feed(
    db: Database, worker_id: int, category_id: int | None, params: PageParams
) -> Page[JobOut]:
    """Matching open public jobs and direct requests, newest first (REQ-JOB-3, REQ-BID-8)."""
    async with db.connection() as conn:
        rows = await repo.feed(conn, worker_id, category_id, params.size + 1, params.offset)
    return _page(rows, params, worker_id)


async def detail(db: Database, viewer_id: int, job_id: int) -> JobOut:
    """One job. Anyone who may not see it gets 404, so job ids reveal nothing."""
    async with db.connection() as conn:
        row = await repo.get_for_viewer(conn, job_id, viewer_id)
    if row is None or not can_see(row, viewer_id):
        raise job_not_found()
    return to_out(row, viewer_id)


async def cancel(db: Database, customer_id: int, job_id: int) -> JobOut:
    """Owner cancels an OPEN job: pending bids become REJECTED and their workers (and a
    direct request's target) are told (REQ-JOB-6)."""
    async with db.transaction() as conn:
        job = await repo.lock(conn, job_id)
        if job is None:
            raise job_not_found()
        if job["customer_id"] != customer_id:
            raise Forbidden("NOT_OWNER", "Only the customer who posted this job can cancel it.")
        if job["status"] != "OPEN":
            raise not_open()

        await repo.set_cancelled(conn, job_id, None)
        told = set(await repo.reject_pending_bids(conn, job_id))
        if job["target_worker_id"] is not None:
            told.add(job["target_worker_id"])
        await notify.add_many(
            conn, sorted(told), tpl.JOB_CANCELLED, tpl.job_cancelled(job["title"]), "JOB", job_id
        )
        row = await repo.get_for_viewer(conn, job_id, customer_id)

    if row is None:
        raise RuntimeError("job vanished during the request")
    return to_out(row, customer_id)


async def decline(db: Database, worker_id: int, job_id: int, data: DeclineIn) -> JobOut:
    """The target worker declines a direct request: the job becomes CANCELLED with a note
    and the customer is told (REQ-JOB-5). Any pending bid on it is rejected too."""
    async with db.transaction() as conn:
        job = await repo.lock(conn, job_id)
        if job is None:
            raise job_not_found()
        if job["visibility"] != "DIRECT" or job["target_worker_id"] != worker_id:
            # Not theirs to decline. Same answer as an unknown job, unless they can see it.
            row = await repo.get_for_viewer(conn, job_id, worker_id)
            if row is None or not can_see(row, worker_id):
                raise job_not_found()
            raise Forbidden(
                "NOT_TARGET", "Only the worker this request was sent to can decline it."
            )
        if job["status"] != "OPEN":
            raise not_open()

        await repo.set_cancelled(conn, job_id, data.note or DECLINED_NOTE)
        await repo.reject_pending_bids(conn, job_id)
        await notify.add(
            conn,
            job["customer_id"],
            tpl.DIRECT_DECLINED,
            tpl.direct_declined(job["title"]),
            "JOB",
            job_id,
        )
        row = await repo.get_for_viewer(conn, job_id, worker_id)

    if row is None:
        raise RuntimeError("job vanished during the request")
    return to_out(row, worker_id)
