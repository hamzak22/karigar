"""F5 request/response models: bids (REQ-BID-1 to 8)."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_serializer,
    field_validator,
)

from app.schemas.auth import CityOut
from app.schemas.catalog import Category
from app.schemas.jobs import JobStatus, Visibility
from app.schemas.workers import Availability, one_decimal

FeeType = Literal["FLAT", "HOURLY"]
BidStatus = Literal["PENDING", "ACCEPTED", "REJECTED"]
BidSort = Literal["price", "eta", "rating"]
PriceAnswer = Literal["AGREED", "NEW_PRICE", "KEPT"]

# TBD-4: the worker picks one of these arrival times (minutes); the database checks it too.
EtaMinutes = Literal[30, 60, 120, 240, 480, 1440]

BidNote = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class BidIn(BaseModel):
    """A worker's offer on a job. Status is never accepted from the client (REQ-BID-4)."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {"amount": 1500, "fee_type": "FLAT", "eta_minutes": 60, "note": "Today"}
        },
    )

    amount: int = Field(gt=0, le=10_000_000)  # whole PKR (REQ-BID-1)
    fee_type: FeeType
    eta_minutes: EtaMinutes
    note: BidNote | None = None

    def model_post_init(self, _: object) -> None:
        if self.note == "":
            self.note = None


class PriceRequestIn(BaseModel):
    """The customer asks for a lower price, in the bid's own fee type. It must be below the
    bid's price, which the service checks."""

    model_config = ConfigDict(
        extra="forbid", json_schema_extra={"example": {"amount": 4000, "note": "It is a small job"}}
    )

    amount: int = Field(gt=0, le=10_000_000)
    note: BidNote | None = None

    def model_post_init(self, _: object) -> None:
        if self.note == "":
            self.note = None


class PriceAnswerIn(BaseModel):
    """The worker's answer. NEW_PRICE needs an amount between the asked price and the bid's; the
    service checks it."""

    model_config = ConfigDict(
        extra="forbid", json_schema_extra={"example": {"answer": "NEW_PRICE", "amount": 4500}}
    )

    answer: PriceAnswer
    # validate_default: the check below runs even when `amount` is left out.
    amount: int | None = Field(None, gt=0, le=10_000_000, validate_default=True)

    @field_validator("amount")
    @classmethod
    def _only_for_a_new_price(cls, value: int | None, info: ValidationInfo) -> int | None:
        answer = info.data.get("answer")  # absent when the answer itself was invalid
        if answer == "NEW_PRICE" and value is None:
            raise ValueError("Enter your new price")
        if answer in ("AGREED", "KEPT") and value is not None:
            raise ValueError("An amount is only needed for a new price")
        return value


class PriceRequestOut(BaseModel):
    """The latest price request on a bid. `answer` is null while the worker has not answered."""

    asked: int
    note: str | None
    old_amount: int  # the bid's price when the customer asked
    answer: PriceAnswer | None
    created_at: datetime


class BidderOut(BaseModel):
    """The worker behind a bid, as the job's customer sees them. No phone (BR-10)."""

    worker_id: int
    full_name: str
    avg_rating: Decimal
    rating_count: int
    experience_years: int
    availability: Availability

    @field_serializer("avg_rating")
    def _rating(self, value: Decimal) -> float:
        return one_decimal(value)  # BR-13


class BidOut(BaseModel):
    bid_id: int
    job_id: int
    amount: int
    fee_type: FeeType
    eta_minutes: int
    note: str | None
    status: BidStatus
    created_at: datetime
    worker: BidderOut
    price_request: PriceRequestOut | None
    price_requests_left: int  # how many more times the customer may ask


class BidJobOut(BaseModel):
    """The job a worker bid on, in short."""

    job_id: int
    title: str
    status: JobStatus
    visibility: Visibility
    category: Category
    city: CityOut
    area: str


class MyBidOut(BaseModel):
    """One of the caller's own bids (REQ-BID-7). `booking_id` is set once it is accepted."""

    bid_id: int
    amount: int
    fee_type: FeeType
    eta_minutes: int
    note: str | None
    status: BidStatus
    created_at: datetime
    job: BidJobOut
    booking_id: int | None
    price_request: PriceRequestOut | None
