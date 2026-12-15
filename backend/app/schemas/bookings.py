"""F6 to F8 request/response models: bookings, their lifecycle and reviews.

REQ-BOOK-1 to 7, REQ-LIFE-1 to 8, REQ-REV-1 to 6.
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)

from app.schemas.auth import CityOut
from app.schemas.bids import FeeType
from app.schemas.catalog import Category

BookingStatus = Literal[
    "SCHEDULED", "IN_PROGRESS", "AWAITING_CONFIRMATION", "COMPLETED", "CANCELLED"
]
Side = Literal["CUSTOMER", "WORKER"]

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
ReviewComment = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class StatusChangeIn(BaseModel):
    """Move a booking along its lifecycle (BR-8). A cancellation needs a reason (REQ-LIFE-7).

    So does IN_PROGRESS when the customer sends unfinished work back, but not when the worker
    starts; that depends on the booking, so the service checks it.
    """

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"example": {"status": "CANCELLED", "reason": "Customer not home"}},
    )

    status: BookingStatus
    # validate_default: the checks below run even when `reason` is left out.
    reason: Reason | None = Field(None, validate_default=True)

    @field_validator("reason", mode="before")
    @classmethod
    def _blank_is_missing(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("reason")
    @classmethod
    def _only_where_it_is_shown(cls, value: str | None, info: ValidationInfo) -> str | None:
        status = info.data.get("status")  # absent when status itself was invalid
        if status == "CANCELLED" and value is None:
            raise ValueError("Please say why you are cancelling")
        if status not in (None, "CANCELLED", "IN_PROGRESS") and value is not None:
            raise ValueError("A reason is only needed when cancelling or sending work back")
        return value


class ReviewIn(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"example": {"rating": 5, "comment": "On time and tidy work."}},
    )

    rating: int = Field(ge=1, le=5)  # whole stars (REQ-REV-2)
    comment: ReviewComment | None = None

    def model_post_init(self, _: object) -> None:
        if self.comment == "":
            self.comment = None


class PartyOut(BaseModel):
    """The other side of a booking. The phone shows only to the two parties (BR-10)."""

    user_id: int
    full_name: str
    phone: str | None  # None once the account has been deleted (TBD-6)


class BookingJobOut(BaseModel):
    job_id: int
    title: str
    description: str
    category: Category
    city: CityOut
    area: str
    address_detail: str | None  # visible to both parties once booked (REQ-BOOK-6)


class BookingReviewOut(BaseModel):
    review_id: int
    rating: int
    comment: str | None
    created_at: datetime


class BookingOut(BaseModel):
    """A booking as one of its two parties sees it.

    `my_role` says which side the caller is on. `allowed_actions` lists the statuses the caller
    may move it to now (BR-8), so the client shows only valid buttons. `can_review` is true for
    the customer of a completed booking that has no review yet (BR-9). `confirm_by` is set while the
    work waits for the customer's confirmation: after it, the booking completes by itself.
    `not_done_reason` is why the customer last sent the work back.
    """

    booking_id: int
    status: BookingStatus
    agreed_price: int
    fee_type: FeeType
    created_at: datetime
    started_at: datetime | None
    done_at: datetime | None  # when the worker last marked it done
    confirm_by: datetime | None
    not_done_reason: str | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    cancelled_by: Side | None
    cancel_reason: str | None
    job: BookingJobOut
    customer: PartyOut
    worker: PartyOut
    my_role: Side
    allowed_actions: list[BookingStatus]
    review: BookingReviewOut | None
    can_review: bool


class ReviewOut(BaseModel):
    review_id: int
    booking_id: int
    worker_id: int
    rating: int
    comment: str | None
    created_at: datetime
