"""F4 request/response models: public and direct jobs (REQ-JOB-1 to 10)."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.schemas.auth import CityOut
from app.schemas.catalog import Category

Visibility = Literal["PUBLIC", "DIRECT"]
JobStatus = Literal["OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"]

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=100)]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1000)
]
Area = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
AddressDetail = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class JobIn(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "category_id": 2,
                "title": "Kitchen tap leaking",
                "description": "The mixer tap drips all night; may need a new cartridge.",
                "city_id": 1,
                "area": "F-7/2",
                "address_detail": "House 12, Street 30",
                "budget": 2000,
                "visibility": "PUBLIC",
            }
        }
    )

    category_id: int = Field(gt=0)
    title: Title
    description: Description
    city_id: int = Field(gt=0)
    area: Area
    address_detail: AddressDetail | None = None  # shown to the worker only once booked
    budget: int | None = Field(None, gt=0, le=10_000_000)  # whole PKR, optional
    visibility: Visibility
    target_worker_id: int | None = Field(None, gt=0)  # required for DIRECT, absent for PUBLIC

    @model_validator(mode="after")
    def _target_matches_visibility(self) -> "JobIn":
        if self.address_detail == "":
            self.address_detail = None
        if self.visibility == "DIRECT" and self.target_worker_id is None:
            raise ValueError("Choose the worker to send this request to")
        if self.visibility == "PUBLIC" and self.target_worker_id is not None:
            raise ValueError("A public job cannot name a worker; choose a direct request")
        return self


class DeclineIn(BaseModel):
    note: Note | None = None  # optional reason shown to the customer


class PersonOut(BaseModel):
    user_id: int
    full_name: str


class JobOut(BaseModel):
    """A job as one viewer may see it.

    `address_detail` is null unless the viewer owns the job or is the booked worker (BR-10).
    `bid_count` is filled only for the owner (bids are private, BR-5).
    `has_bid` says whether the viewing worker has already bid on it, and `my_bid_status` how that
    bid stands.
    `booking_id` is filled once a bid is accepted, for the customer and the booked worker only.
    `is_saved` says whether the viewing worker has saved it (F11).
    """

    job_id: int
    title: str
    description: str
    category: Category
    city: CityOut
    area: str
    address_detail: str | None
    budget: int | None
    visibility: Visibility
    status: JobStatus
    cancel_note: str | None
    created_at: datetime
    customer: PersonOut
    target_worker: PersonOut | None
    is_owner: bool
    bid_count: int | None
    has_bid: bool
    my_bid_status: Literal["PENDING", "ACCEPTED", "REJECTED"] | None = None
    booking_id: int | None = None
    is_saved: bool = False


class SavedJobOut(BaseModel):
    """A saved job (F11). `available` is false once the job is no longer open to the worker
    (REQ-SAVE-4): it was booked, completed or cancelled, or the worker moved away."""

    saved_at: datetime
    available: bool
    job: JobOut
