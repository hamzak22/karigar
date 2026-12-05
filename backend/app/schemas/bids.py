"""F5 request/response models: bids (REQ-BID-1 to 8)."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_serializer

from app.schemas.auth import CityOut
from app.schemas.catalog import Category
from app.schemas.jobs import JobStatus, Visibility
from app.schemas.workers import Availability, one_decimal

FeeType = Literal["FLAT", "HOURLY"]
BidStatus = Literal["PENDING", "ACCEPTED", "REJECTED"]
BidSort = Literal["price", "eta", "rating"]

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
