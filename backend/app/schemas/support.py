"""Help & support request/response models: a user's requests to the Karigar team."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SupportTopic = Literal["ACCOUNT", "JOB", "BOOKING", "PAYMENT", "SAFETY", "APP_PROBLEM", "OTHER"]
TicketStatus = Literal["OPEN", "IN_PROGRESS", "RESOLVED"]


class TicketIn(BaseModel):
    """A new support request. `booking_id` is optional and must be one of the caller's."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "topic": "BOOKING",
                "subject": "Worker did not arrive",
                "message": "The booking was for 10 am and nobody came or called.",
                "booking_id": 12,
            }
        },
    )

    topic: SupportTopic
    subject: str
    message: str
    booking_id: int | None = Field(None, gt=0)

    @field_validator("subject")
    @classmethod
    def _subject(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Add a short subject (at least 3 characters)")
        if len(value) > 100:
            raise ValueError("Keep the subject to 100 characters")
        return value

    @field_validator("message")
    @classmethod
    def _message(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 10:
            raise ValueError("Tell us a little more (at least 10 characters)")
        if len(value) > 2000:
            raise ValueError("Keep the message to 2000 characters")
        return value


class TicketOut(BaseModel):
    ticket_id: int
    topic: SupportTopic
    subject: str
    message: str
    booking_id: int | None
    status: TicketStatus
    reply: str | None  # the team's answer, once there is one
    created_at: datetime
    updated_at: datetime
