"""F6 Accept a bid and F7 the booking lifecycle.

Rules: REQ-BOOK-1 to 7 (accept in one transaction: booking, bid statuses, job status,
notifications), BR-6 (one booking per job), BR-7 (only an open job's pending bid), BR-8 (the
transition table: the worker marks the work done, then the customer confirms it or 48 hours
pass), BR-10 (phone and address only to the two parties), REQ-LIFE-1 to 8.
"""

from datetime import timedelta
from typing import Final, Literal

from app.core.db import Conn, Database
from app.core.errors import Conflict, Forbidden, NotFound, RuleViolation
from app.repositories import bids as bids_repo
from app.repositories import bookings as repo
from app.repositories import jobs as jobs_repo
from app.repositories import notifications as notify
from app.repositories import reviews as reviews_repo
from app.schemas.auth import CityOut
from app.schemas.bookings import (
    BookingJobOut,
    BookingOut,
    BookingReviewOut,
    BookingStatus,
    PartyOut,
    Side,
    StatusChangeIn,
)
from app.schemas.catalog import Category
from app.schemas.common import Page, PageParams
from app.services import bids as bids_service
from app.services import jobs as jobs_service
from app.services import notification_templates as tpl

# BR-8: the only allowed moves, and who may make each (guide section 4.2).
TRANSITIONS: Final[dict[tuple[BookingStatus, BookingStatus], frozenset[Side]]] = {
    ("SCHEDULED", "IN_PROGRESS"): frozenset({"WORKER"}),
    ("IN_PROGRESS", "AWAITING_CONFIRMATION"): frozenset({"WORKER"}),
    ("AWAITING_CONFIRMATION", "COMPLETED"): frozenset({"CUSTOMER"}),
    ("AWAITING_CONFIRMATION", "IN_PROGRESS"): frozenset({"CUSTOMER"}),
    ("SCHEDULED", "CANCELLED"): frozenset({"WORKER", "CUSTOMER"}),
    ("IN_PROGRESS", "CANCELLED"): frozenset({"WORKER", "CUSTOMER"}),
}
# How long the customer has to answer before the work counts as confirmed. The notification
# (notification_templates.booking_done) and the FAQ say 48 hours too.
CONFIRM_WITHIN: Final = timedelta(hours=48)
# REQ-LIFE-6: the job follows its booking once the booking ends.
JOB_STATUS_AFTER: Final[dict[BookingStatus, str]] = {
    "COMPLETED": "COMPLETED",
    "CANCELLED": "CANCELLED",
}


def booking_not_found() -> NotFound:
    return NotFound("BOOKING_NOT_FOUND", "We could not find this booking.")


def role_of(row: dict, user_id: int) -> Side | None:
    """Which side of the booking the user is on; None if they are not part of it."""
    if row["customer_id"] == user_id:
        return "CUSTOMER"
    if row["worker_id"] == user_id:
        return "WORKER"
    return None


def allowed_actions(status: str, role: str) -> list[BookingStatus]:
    return [to for (frm, to), roles in TRANSITIONS.items() if frm == status and role in roles]


def to_out(row: dict, me: int) -> BookingOut:
    role = role_of(row, me)
    if role is None:  # callers check membership first
        raise RuntimeError("booking shown to someone who is not part of it")
    review = (
        BookingReviewOut(
            review_id=row["review_id"],
            rating=row["rating"],
            comment=row["comment"],
            created_at=row["reviewed_at"],
        )
        if row["review_id"] is not None
        else None
    )
    return BookingOut(
        booking_id=row["booking_id"],
        status=row["status"],
        agreed_price=row["agreed_price"],
        fee_type=row["fee_type"],
        created_at=row["created_at"],
        started_at=row["started_at"],
        done_at=row["done_at"],
        confirm_by=(
            row["done_at"] + CONFIRM_WITHIN if row["status"] == "AWAITING_CONFIRMATION" else None
        ),
        not_done_reason=row["not_done_reason"],
        completed_at=row["completed_at"],
        cancelled_at=row["cancelled_at"],
        cancelled_by=role_of(row, row["cancelled_by"]) if row["cancelled_by"] else None,
        cancel_reason=row["cancel_reason"],
        job=BookingJobOut(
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
            address_detail=row["address_detail"],
        ),
        customer=PartyOut(
            user_id=row["customer_id"], full_name=row["customer_name"], phone=row["customer_phone"]
        ),
        worker=PartyOut(
            user_id=row["worker_id"], full_name=row["worker_name"], phone=row["worker_phone"]
        ),
        my_role=role,
        allowed_actions=allowed_actions(row["status"], role),
        review=review,
        can_review=role == "CUSTOMER" and row["status"] == "COMPLETED" and review is None,
    )


# --- F6 Accept --------------------------------------------------------------------------------


async def accept_bid(db: Database, customer_id: int, bid_id: int) -> BookingOut:
    """The customer accepts one pending bid on their open job (REQ-BOOK-1 to 7, Fig. 5).

    One transaction, with the job row locked FOR UPDATE: create the SCHEDULED booking at the
    bid's price, mark the bid ACCEPTED and every other pending bid REJECTED, move the job to
    IN_PROGRESS and notify the workers. Accepts sent at the same time run one after the other;
    the first wins and the rest see a closed job (409).
    """
    async with db.transaction() as conn:
        job = await bids_repo.lock_job_of_bid(conn, bid_id)
        if job is None:
            raise bids_service.bid_not_found()
        bid = await bids_repo.get(conn, bid_id)  # read after the lock: always current
        if bid is None:
            raise bids_service.bid_not_found()
        if job["customer_id"] != customer_id:
            if bid["worker_id"] == customer_id:  # the bidder may know the id; nobody else
                raise Forbidden(
                    "NOT_OWNER", "Only the customer who posted this job can accept an offer."
                )
            raise bids_service.bid_not_found()  # BR-5: bid ids reveal nothing
        if bid["worker_id"] == customer_id:  # BR-1 revised; the no_self_bid trigger stops it
            raise RuleViolation("OWN_JOB", "You cannot book yourself.")
        if job["status"] != "OPEN":
            raise jobs_service.not_open()  # BR-6
        if bid["status"] != "PENDING":
            raise bids_service.bid_not_pending()  # BR-7

        booking_id = await repo.insert_booking(
            conn,
            job_id=job["job_id"],
            bid_id=bid_id,
            customer_id=customer_id,
            worker_id=bid["worker_id"],
            agreed_price=bid["amount"],
            fee_type=bid["fee_type"],
        )
        await bids_repo.set_status(conn, bid_id, "ACCEPTED")
        losers = await jobs_repo.reject_pending_bids(conn, job["job_id"])
        await jobs_repo.set_status(conn, job["job_id"], "IN_PROGRESS")

        title = job["title"]
        await notify.add(
            conn, bid["worker_id"], tpl.BID_ACCEPTED, tpl.bid_accepted(title), "BOOKING", booking_id
        )
        await notify.add_many(
            conn,
            sorted(losers),
            tpl.BID_NOT_CHOSEN,
            tpl.bid_not_chosen(title),
            "JOB",
            job["job_id"],
        )
        row = await repo.get(conn, booking_id)

    if row is None:
        raise RuntimeError("booking vanished during the request")
    return to_out(row, customer_id)


# --- F7 Lifecycle -----------------------------------------------------------------------------


async def list_own(
    db: Database, user_id: int, side: Side | None, status: str | None, params: PageParams
) -> Page[BookingOut]:
    """The caller's bookings as customer, worker or both, newest first (REQ-LIFE-8)."""
    async with db.connection() as conn:
        rows = await repo.list_for_user(conn, user_id, side, status, params.size + 1, params.offset)
    return Page[BookingOut](
        items=[to_out(r, user_id) for r in rows[: params.size]],
        page=params.page,
        size=params.size,
        has_more=len(rows) > params.size,
    )


async def detail(db: Database, user_id: int, booking_id: int) -> BookingOut:
    """One booking, for its two parties only; anyone else gets 404 (REQ-BOOK-6, BR-10)."""
    async with db.connection() as conn:
        row = await repo.get(conn, booking_id)
    if row is None or role_of(row, user_id) is None:
        raise booking_not_found()
    return to_out(row, user_id)


def _invalid_move(current: str, target: str) -> Conflict:
    if current == "COMPLETED":
        message = "This booking is already completed."
    elif current == "CANCELLED":
        message = "This booking has been cancelled."
    elif target == "SCHEDULED":
        message = "A booking cannot go back to scheduled."
    elif current == target:
        message = (
            "The work has already started."
            if current == "IN_PROGRESS"
            else "The work is already marked as done."
        )
    elif current == "AWAITING_CONFIRMATION":  # -> CANCELLED
        message = "The work is marked as done, so the booking can no longer be cancelled."
    elif current == "IN_PROGRESS":  # -> COMPLETED
        message = "The worker has to mark the work as done first."
    else:  # SCHEDULED -> AWAITING_CONFIRMATION or COMPLETED
        message = "Start the work before marking it as done."
    return Conflict("INVALID_TRANSITION", message)


def _not_your_move(current: str, target: str) -> Forbidden:
    if current == "AWAITING_CONFIRMATION":
        return Forbidden("NOT_ALLOWED", "Only the customer can say whether the work is finished.")
    action = "start the work" if target == "IN_PROGRESS" else "mark the work as done"
    return Forbidden("NOT_ALLOWED", f"Only the worker can {action}.")


def _check_reason(current: str, data: StatusChangeIn) -> None:
    """IN_PROGRESS needs a reason when work is sent back, and takes none when it starts. The
    request model has checked the other moves."""
    if data.status != "IN_PROGRESS":
        return
    if current == "AWAITING_CONFIRMATION" and data.reason is None:
        message = "Please say what is not finished"
    elif current == "SCHEDULED" and data.reason is not None:
        message = "A reason is not needed to start the work"
    else:
        return
    raise RuleViolation("VALIDATION_ERROR", message, fields={"reason": message})


async def change_status(
    db: Database, user_id: int, booking_id: int, data: StatusChangeIn
) -> BookingOut:
    """Apply one step of the transition table (BR-8) and tell the other party.

    Not a party: 404. A move the table does not have: 409 INVALID_TRANSITION. A move the
    caller's side may not make: 403 NOT_ALLOWED. Completing or cancelling also closes the job.
    """
    async with db.transaction() as conn:
        booking = await repo.lock(conn, booking_id)
        if booking is None:
            raise booking_not_found()
        role = role_of(booking, user_id)
        if role is None:
            raise booking_not_found()

        current, target = booking["status"], data.status
        roles = TRANSITIONS.get((current, target))
        if roles is None:
            raise _invalid_move(current, target)
        if role not in roles:
            raise _not_your_move(current, target)
        _check_reason(current, data)

        changed = await repo.change_status(
            conn,
            booking_id,
            current,
            target,
            cancelled_by=user_id if target == "CANCELLED" else None,
            reason=data.reason,
        )
        if not changed:  # the row is locked, so this means a bug, not a race
            raise RuntimeError("booking status changed under its lock")
        if target in JOB_STATUS_AFTER:
            await jobs_repo.set_status(conn, booking["job_id"], JOB_STATUS_AFTER[target])
        await _notify_other_party(conn, booking, role, current, target)
        row = await repo.get(conn, booking_id)

    if row is None:
        raise RuntimeError("booking vanished during the request")
    return to_out(row, user_id)


async def _notify_other_party(
    conn: Conn, booking: dict, role: Side, current: str, target: str
) -> None:
    title = booking["title"]
    if current == "AWAITING_CONFIRMATION" and target == "IN_PROGRESS":
        to, type_, message = booking["worker_id"], tpl.BOOKING_NOT_DONE, tpl.booking_not_done(title)
    elif target == "IN_PROGRESS":
        to, type_, message = booking["customer_id"], tpl.BOOKING_STARTED, tpl.booking_started(title)
    elif target == "AWAITING_CONFIRMATION":
        to, type_, message = booking["customer_id"], tpl.BOOKING_DONE, tpl.booking_done(title)
    elif target == "COMPLETED":
        to, type_ = booking["worker_id"], tpl.BOOKING_CONFIRMED
        message = tpl.booking_confirmed(title)
    elif role == "WORKER":  # cancelled by the worker
        to, type_ = booking["customer_id"], tpl.BOOKING_CANCELLED
        message = tpl.booking_cancelled_by_worker(title)
    else:  # cancelled by the customer
        to, type_ = booking["worker_id"], tpl.BOOKING_CANCELLED
        message = tpl.booking_cancelled_by_customer(title)
    await notify.add(conn, to, type_, message, "BOOKING", booking["booking_id"])


# --- Completed without the customer -----------------------------------------------------------


async def _tell_both_completed(conn: Conn, booking: dict) -> None:
    title, ref = booking["title"], booking["booking_id"]
    message = tpl.booking_completed(title)
    await notify.add(conn, booking["customer_id"], tpl.BOOKING_COMPLETED, message, "BOOKING", ref)
    message = tpl.booking_confirmed(title)
    await notify.add(conn, booking["worker_id"], tpl.BOOKING_CONFIRMED, message, "BOOKING", ref)


async def complete_overdue(db: Database, batch: int = 100) -> int:
    """Complete the bookings whose customer did not answer within CONFIRM_WITHIN, and tell both
    sides. Returns how many. Safe to run at the same time as itself or as any status change."""
    total = 0
    while True:
        async with db.transaction() as conn:
            rows = await repo.complete_overdue(conn, CONFIRM_WITHIN, batch)
            for row in rows:
                await jobs_repo.set_status(conn, row["job_id"], "COMPLETED")
                await _tell_both_completed(conn, row)
        total += len(rows)
        if len(rows) < batch:
            return total


async def settle(
    db: Database,
    booking_id: int,
    target: Literal["COMPLETED", "IN_PROGRESS"],
    *,
    dry_run: bool = False,
) -> tuple[str, str]:
    """The team decides when the two sides disagree (scripts/settle_booking.py; no endpoint).

    COMPLETED from in progress or waiting; IN_PROGRESS from waiting, or from completed while
    there is no review. Returns the old status and the job's title. With `dry_run` everything
    runs and is then rolled back.
    """
    async with db.connection() as conn, conn.transaction(force_rollback=dry_run):
        booking = await repo.lock(conn, booking_id)
        if booking is None:
            raise booking_not_found()
        current, title = booking["status"], booking["title"]
        allowed = {
            "COMPLETED": ("IN_PROGRESS", "AWAITING_CONFIRMATION"),
            "IN_PROGRESS": ("AWAITING_CONFIRMATION", "COMPLETED"),
        }[target]
        if current not in allowed:
            raise Conflict("INVALID_TRANSITION", f"A {current} booking cannot become {target}.")
        if current == "COMPLETED" and await reviews_repo.exists_for_booking(conn, booking_id):
            raise Conflict("ALREADY_REVIEWED", "This booking has a review, so it stays completed.")

        await repo.change_status(conn, booking_id, current, target)
        await jobs_repo.set_status(conn, booking["job_id"], target)
        if target == "COMPLETED":
            await _tell_both_completed(conn, booking)
        else:
            for to, message in (
                (booking["customer_id"], tpl.booking_reopened(title)),
                (booking["worker_id"], tpl.booking_reopened_worker(title)),
            ):
                await notify.add(conn, to, tpl.BOOKING_REOPENED, message, "BOOKING", booking_id)
    return current, title
