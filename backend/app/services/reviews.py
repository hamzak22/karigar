"""F8 Reviews: the customer rates a completed booking once; the worker's rating is
recalculated in the same transaction.

Rules: REQ-REV-1 to 4, BR-9 (only a COMPLETED booking, one review each), BR-13 (average kept
to 2 decimals, shown to 1), BR-1 revised (no self-review).
"""

from app.core.db import Database
from app.core.errors import Conflict, Forbidden, RuleViolation
from app.repositories import bookings as bookings_repo
from app.repositories import notifications as notify
from app.repositories import reviews as repo
from app.schemas.bookings import ReviewIn, ReviewOut
from app.services import notification_templates as tpl
from app.services.bookings import booking_not_found, role_of


async def submit(db: Database, customer_id: int, booking_id: int, data: ReviewIn) -> ReviewOut:
    """Store the review, recompute the worker's rating and tell the worker.

    Not a party: 404. The worker: 403 NOT_CUSTOMER. Not completed: 409 BOOKING_NOT_COMPLETED.
    Already reviewed: 409 ALREADY_REVIEWED. The booking row is locked, so a double submit
    stores one review.
    """
    async with db.transaction() as conn:
        booking = await bookings_repo.lock(conn, booking_id)
        if booking is None:
            raise booking_not_found()
        role = role_of(booking, customer_id)
        if role is None:
            raise booking_not_found()
        if booking["customer_id"] == booking["worker_id"]:  # no_self_booking makes it impossible
            raise RuleViolation("SELF_REVIEW", "You cannot review yourself.")
        if role != "CUSTOMER":
            raise Forbidden("NOT_CUSTOMER", "Only the customer can review this booking.")
        if booking["status"] != "COMPLETED":
            raise Conflict(
                "BOOKING_NOT_COMPLETED", "You can leave a review once the work is complete."
            )
        if await repo.exists_for_booking(conn, booking_id):
            raise repo.already_reviewed()

        row = await repo.insert_review(
            conn,
            booking_id=booking_id,
            customer_id=customer_id,
            worker_id=booking["worker_id"],
            rating=data.rating,
            comment=data.comment,
        )
        await repo.recalculate_rating(conn, booking["worker_id"])
        await notify.add(
            conn,
            booking["worker_id"],
            tpl.REVIEW_POSTED,
            tpl.review_posted(data.rating, booking["title"]),
            "REVIEW",
            row["review_id"],
        )
    return ReviewOut(**row)
