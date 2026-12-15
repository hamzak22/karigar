"""F5 Bidding: submit a bid, list a job's bids (customer), list my bids (worker), decline a bid,
and agree on a lower price.

Rules: REQ-BID-1 to 8, BR-3 (a public job takes bids only from workers in its city and trade;
a direct job only from its target), BR-4 (one bid per worker per job), BR-5 (bids are private
to the job's customer), BR-1 revised (no bid on your own job).

A bid's price can only go down, and only at the customer's request. So a customer who accepts
while the worker is changing it never pays more than they saw.
"""

from typing import Final

from app.core.db import Conn, Database
from app.core.errors import Conflict, Forbidden, NotFound, RuleViolation
from app.repositories import bids as repo
from app.repositories import jobs as jobs_repo
from app.repositories import notifications as notify
from app.schemas.auth import CityOut
from app.schemas.bids import (
    BidderOut,
    BidIn,
    BidJobOut,
    BidOut,
    BidSort,
    MyBidOut,
    PriceAnswerIn,
    PriceRequestIn,
    PriceRequestOut,
)
from app.schemas.catalog import Category
from app.schemas.common import Page, PageParams
from app.services import jobs as jobs_service
from app.services import notification_templates as tpl

MAX_PRICE_REQUESTS: Final = 3  # per bid; the CHECK on bid_price_requests.round agrees


def _price_request_out(row: dict) -> PriceRequestOut | None:
    if row["round"] is None:
        return None
    return PriceRequestOut(
        asked=row["asked"],
        note=row["asked_note"],
        old_amount=row["old_amount"],
        answer=row["answer"],
        created_at=row["asked_at"],
    )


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
        price_request=_price_request_out(row),
        price_requests_left=MAX_PRICE_REQUESTS - (row["round"] or 0),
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
        price_request=_price_request_out(row),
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


# --- Answering a bid -------------------------------------------------------------------------


def _check_open(job: dict, bid: dict) -> None:
    if job["status"] != "OPEN":
        raise jobs_service.not_open()
    if bid["status"] != "PENDING":
        raise bid_not_pending()


async def lock_for_customer(conn: Conn, customer_id: int, bid_id: int) -> tuple[dict, dict]:
    """Lock the job of a bid the customer wants to act on; returns the job and the bid.

    Unknown bid, or a stranger: 404. The bidder: 403 NOT_OWNER. The job closed: 409
    JOB_NOT_OPEN (BR-6). The bid no longer pending: 409 BID_NOT_PENDING (BR-7).
    """
    job = await repo.lock_job_of_bid(conn, bid_id)
    if job is None:
        raise bid_not_found()
    bid = await repo.get(conn, bid_id)  # read after the lock: always current
    if bid is None:
        raise bid_not_found()
    if job["customer_id"] != customer_id:
        if bid["worker_id"] == customer_id:  # the bidder may know the id; nobody else
            raise Forbidden(
                "NOT_OWNER", "Only the customer who posted this job can answer its offers."
            )
        raise bid_not_found()  # BR-5: bid ids reveal nothing
    _check_open(job, bid)
    return job, bid


async def decline(db: Database, customer_id: int, bid_id: int) -> BidOut:
    """The customer turns one bid down for good; the job stays open for the others. The worker
    cannot bid on it again (BR-4)."""
    async with db.transaction() as conn:
        job, bid = await lock_for_customer(conn, customer_id, bid_id)
        await repo.set_status(conn, bid_id, "REJECTED")
        message = tpl.bid_declined(job["title"])
        await notify.add(conn, bid["worker_id"], tpl.BID_DECLINED, message, "BID", bid_id)
        row = await repo.get_with_worker(conn, bid_id)
    if row is None:
        raise RuntimeError("bid vanished during the request")
    return to_out(row)


async def ask_lower_price(
    db: Database, customer_id: int, bid_id: int, data: PriceRequestIn
) -> BidOut:
    """The customer asks the worker for a lower price. The bid stays as it is, and can still be
    accepted, until the worker answers. One request at a time, MAX_PRICE_REQUESTS per bid."""
    async with db.transaction() as conn:
        job, bid = await lock_for_customer(conn, customer_id, bid_id)
        last = await repo.latest_price_request(conn, bid_id)
        if last is not None and last["answer"] is None:
            raise Conflict("PRICE_REQUEST_OPEN", "The worker has not answered your last price yet.")
        round_ = last["round"] + 1 if last is not None else 1
        if round_ > MAX_PRICE_REQUESTS:
            raise Conflict(
                "PRICE_REQUEST_LIMIT",
                f"You can ask for a lower price {MAX_PRICE_REQUESTS} times on each offer.",
            )
        if data.amount >= bid["amount"]:
            message = f"Enter less than the current price, Rs {bid['amount']:,}"
            raise RuleViolation("PRICE_NOT_LOWER", message, fields={"amount": message})

        await repo.insert_price_request(
            conn, bid_id, round_, old_amount=bid["amount"], asked=data.amount, note=data.note
        )
        message = tpl.price_request(data.amount, job["title"])
        await notify.add(conn, bid["worker_id"], tpl.PRICE_REQUEST, message, "BID", bid_id)
        row = await repo.get_with_worker(conn, bid_id)
    if row is None:
        raise RuntimeError("bid vanished during the request")
    return to_out(row)


async def answer_price(db: Database, worker_id: int, bid_id: int, data: PriceAnswerIn) -> MyBidOut:
    """The worker agrees to the asked price, names one in between, or keeps theirs. None of these
    books the job: the customer still has to accept the bid."""
    async with db.transaction() as conn:
        job = await repo.lock_job_of_bid(conn, bid_id)
        bid = await repo.get(conn, bid_id)  # read after the lock: always current
        if job is None or bid is None or bid["worker_id"] != worker_id:
            raise bid_not_found()
        _check_open(job, bid)
        request = await repo.latest_price_request(conn, bid_id)
        if request is None or request["answer"] is not None:
            raise Conflict("NO_PRICE_REQUEST", "There is no price request to answer.")

        title = job["title"]
        if data.answer == "AGREED":
            amount = request["asked"]
            message = tpl.price_agreed(amount, title)
        elif data.answer == "KEPT" or data.amount is None:  # the model requires it otherwise
            amount = bid["amount"]
            message = tpl.price_kept(amount, title)
        else:
            amount = data.amount
            if not request["asked"] < amount < bid["amount"]:
                error = (
                    f"Enter more than Rs {request['asked']:,} and less than Rs {bid['amount']:,}"
                )
                raise RuleViolation("PRICE_OUT_OF_RANGE", error, fields={"amount": error})
            message = tpl.price_changed(amount, title)

        await repo.answer_price_request(
            conn, bid_id, request["round"], answer=data.answer, new_amount=amount
        )
        await notify.add(conn, job["customer_id"], tpl.PRICE_ANSWER, message, "JOB", job["job_id"])
        row = await repo.get_own(conn, bid_id)
    if row is None:
        raise RuntimeError("bid vanished during the request")
    return _my_bid_out(row)
