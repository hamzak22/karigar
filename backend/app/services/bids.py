"""F5 Bidding: submit a bid, list a job's bids (customer), list my bids (worker).

Rules: REQ-BID-1 to 8, BR-3 (a public job takes bids only from workers in its city and trade;
a direct job only from its target), BR-4 (one bid per worker per job), BR-5 (bids are private
to the job's customer), BR-1 revised (no bid on your own job).
"""

from app.core.db import Database
from app.core.errors import Conflict, Forbidden, NotFound, RuleViolation
from app.repositories import bids as repo
from app.repositories import jobs as jobs_repo
from app.repositories import notifications as notify
from app.schemas.auth import CityOut
from app.schemas.bids import BidderOut, BidIn, BidJobOut, BidOut, BidSort, MyBidOut
from app.schemas.catalog import Category
from app.schemas.common import Page, PageParams
from app.services import jobs as jobs_service
from app.services import notification_templates as tpl


def to_out(row: dict) -> BidOut:
    return BidOut(
        bid_id=row["bid_id"],
        job_id=row["job_id"],
        amount=row["amount"],
        fee_type=row["fee_type"],
        eta_minutes=row["eta_minutes"],
        note=row["note"],
        status=row["status"],
        created_at=row["created_at"],
        worker=BidderOut(
            worker_id=row["worker_id"],
            full_name=row["full_name"],
            avg_rating=row["avg_rating"],
            rating_count=row["rating_count"],
            experience_years=row["experience_years"],
            availability=row["availability"],
        ),
    )


def _my_bid_out(row: dict) -> MyBidOut:
    return MyBidOut(
        bid_id=row["bid_id"],
        amount=row["amount"],
        fee_type=row["fee_type"],
        eta_minutes=row["eta_minutes"],
        note=row["note"],
        status=row["status"],
        created_at=row["created_at"],
        job=BidJobOut(
            job_id=row["job_id"],
            title=row["title"],
            status=row["job_status"],
            visibility=row["visibility"],
            category=Category(
                category_id=row["category_id"],
                name_en=row["name_en"],
                name_roman_urdu=row["name_roman_urdu"],
                icon_key=row["icon_key"],
            ),
            city=CityOut(city_id=row["city_id"], name=row["city_name"]),
            area=row["area"],
        ),
        booking_id=row["booking_id"],
    )


async def submit(db: Database, worker_id: int, job_id: int, data: BidIn) -> BidOut:
    """Place a PENDING bid and tell the customer (REQ-BID-1 to 4).

    Checks run in the order a worker can act on: a job they cannot see is 404, their own job
    422, a job outside their city or trades 403, a closed job 409, a second bid 409.
    """
    async with db.transaction() as conn:
        if not await repo.lock_worker(conn, worker_id):  # the token said worker; profile gone
            raise Forbidden("NOT_A_WORKER", "Turn on worker mode in your account to use this.")
        job = await repo.lock_job_for_bid(conn, job_id, worker_id)
        if job is None:
            raise jobs_service.job_not_found()
        if job["customer_id"] == worker_id:
            raise RuleViolation("OWN_JOB", "You cannot bid on a job you posted.")
        if job["visibility"] == "DIRECT" and job["target_worker_id"] != worker_id:
            raise jobs_service.job_not_found()  # someone else's direct request stays hidden
        if job["visibility"] == "PUBLIC" and not job["viewer_matches"]:
            raise Forbidden(
                "NOT_MATCHED", "You can only bid on jobs in your city and in your trades."
            )
        if job["status"] != "OPEN":
            raise jobs_service.not_open()
        if job["has_bid"]:
            raise repo.duplicate_bid()

        bid_id = await repo.insert_bid(
            conn,
            job_id=job_id,
            worker_id=worker_id,
            amount=data.amount,
            fee_type=data.fee_type,
            eta_minutes=data.eta_minutes,
            note=data.note,
        )
        await notify.add(
            conn, job["customer_id"], tpl.NEW_BID, tpl.new_bid(job["title"]), "JOB", job_id
        )
        row = await repo.get_with_worker(conn, bid_id)

    if row is None:  # written in this transaction
        raise RuntimeError("bid vanished during the request")
    return to_out(row)


async def list_for_job(
    db: Database, viewer_id: int, job_id: int, sort: BidSort, params: PageParams
) -> Page[BidOut]:
    """The job's bids for its customer only, sorted by price, ETA or rating (REQ-BID-5, 6)."""
    async with db.connection() as conn:
        job = await jobs_repo.get_for_viewer(conn, job_id, viewer_id)
        if job is None or not jobs_service.can_see(job, viewer_id):
            raise jobs_service.job_not_found()
        if job["customer_id"] != viewer_id:  # BR-5: other workers never see bids
            raise Forbidden(
                "NOT_OWNER", "Only the customer who posted this job can see its offers."
            )
        rows = await repo.list_for_job(conn, job_id, sort, params.size + 1, params.offset)
    return Page[BidOut](
        items=[to_out(r) for r in rows[: params.size]],
        page=params.page,
        size=params.size,
        has_more=len(rows) > params.size,
    )


async def list_own(
    db: Database, worker_id: int, status: str | None, params: PageParams
) -> Page[MyBidOut]:
    """The worker's bids with their status, newest first (REQ-BID-7)."""
    async with db.connection() as conn:
        rows = await repo.list_by_worker(conn, worker_id, status, params.size + 1, params.offset)
    return Page[MyBidOut](
        items=[_my_bid_out(r) for r in rows[: params.size]],
        page=params.page,
        size=params.size,
        has_more=len(rows) > params.size,
    )


def bid_not_found() -> NotFound:
    return NotFound("BID_NOT_FOUND", "This offer no longer exists.")


def bid_not_pending() -> Conflict:
    return Conflict("BID_NOT_PENDING", "This offer is no longer available.")
