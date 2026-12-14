"""F10 response models: in-app notifications (REQ-NTF-1 to 6)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

RefType = Literal["JOB", "BID", "BOOKING", "REVIEW", "TICKET"]


class NotificationOut(BaseModel):
    """One notification. `ref_type` and `ref_id` say what it is about, so the client can
    open it: a job, a bid, a booking, a review or a support request."""

    notification_id: int
    type: str
    message: str
    ref_type: RefType | None
    ref_id: int | None
    is_read: bool
    created_at: datetime


class UnreadCountOut(BaseModel):
    unread: int


class MarkedReadOut(BaseModel):
    updated: int  # how many notifications were unread and are now read
