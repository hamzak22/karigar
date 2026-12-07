"""F2 request/response models: worker profile and skills (REQ-PROF-1 to 7)."""

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_serializer,
    model_validator,
)

from app.schemas.auth import CityOut
from app.schemas.catalog import Category

Availability = Literal["AVAILABLE", "BUSY", "OFFLINE"]
Bio = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class ProfileUpdateIn(BaseModel):
    """Change any of the editable fields; leave out what stays the same.

    Rating and review count are not accepted here: only reviews change them (REQ-PROF-5).
    Unknown fields are refused, so a client cannot believe it set them. City is an account
    setting: PATCH /api/auth/me.
    """

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {"bio": "Wiring and DB repairs", "availability": "AVAILABLE"}
        },
    )

    bio: Bio | None = None
    experience_years: int | None = Field(None, ge=0, le=60)
    availability: Availability | None = None

    @model_validator(mode="after")
    def _something_to_change(self) -> "ProfileUpdateIn":
        if self.bio is None and self.experience_years is None and self.availability is None:
            raise ValueError("Send at least one of bio, experience_years or availability")
        return self


class SkillIn(BaseModel):
    category_id: int = Field(gt=0)
    hourly_rate: int = Field(gt=0, le=100_000)  # whole PKR (REQ-PROF-3)


class SkillsIn(BaseModel):
    """The full new skill list: it replaces the old one (an empty list removes all)."""

    model_config = ConfigDict(
        json_schema_extra={"example": {"skills": [{"category_id": 1, "hourly_rate": 800}]}}
    )

    skills: list[SkillIn] = Field(max_length=50)

    @model_validator(mode="after")
    def _one_per_category(self) -> "SkillsIn":
        ids = [s.category_id for s in self.skills]
        if len(ids) != len(set(ids)):
            raise ValueError("Each trade can be listed only once")  # REQ-PROF-4
        return self


class SkillOut(BaseModel):
    category: Category
    hourly_rate: int


class ReviewOut(BaseModel):
    rating: int
    comment: str | None
    customer_name: str  # first name only
    created_at: datetime


def one_decimal(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))  # BR-13


class WorkerProfileOut(BaseModel):
    """A worker's profile. Never includes the phone number (BR-10)."""

    worker_id: int
    full_name: str
    city: CityOut
    bio: str
    experience_years: int
    availability: Availability
    avg_rating: Decimal
    rating_count: int
    skills: list[SkillOut]

    @field_serializer("avg_rating")
    def _rating(self, value: Decimal) -> float:
        return one_decimal(value)


class PublicWorkerProfileOut(WorkerProfileOut):
    recent_reviews: list[ReviewOut]


# ---- F9 search -----------------------------------------------------------------------------

WorkerSort = Literal["rating", "rate"]


class WorkerSearchItem(BaseModel):
    """One worker in search results (REQ-SRCH-1 to 5). Never includes the phone (BR-10).

    `hourly_rate` is the rate for the trade searched for, or the lowest of the worker's rates
    when no trade is given. `skills` lists all of the worker's trades.
    """

    worker_id: int
    full_name: str
    city: CityOut
    bio: str
    experience_years: int
    availability: Availability
    avg_rating: Decimal
    rating_count: int
    hourly_rate: int
    skills: list[SkillOut]

    @field_serializer("avg_rating")
    def _rating(self, value: Decimal) -> float:
        return one_decimal(value)
