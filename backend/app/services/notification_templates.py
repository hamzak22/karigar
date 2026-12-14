"""Notification types and message templates, kept in one place (guide section 4.4).

Messages to workers carry a short Roman Urdu phrase (REQ-UI-8). Every message is cut to the
column's 200 characters by `repositories/notifications.py`, so long job titles are safe.
"""

from typing import Final

# --- Types (REQ-NTF-1) --------------------------------------------------------------------------
NEW_BID: Final = "NEW_BID"
DIRECT_REQUEST: Final = "DIRECT_REQUEST"
DIRECT_DECLINED: Final = "DIRECT_DECLINED"
JOB_CANCELLED: Final = "JOB_CANCELLED"
BID_ACCEPTED: Final = "BID_ACCEPTED"
BID_NOT_CHOSEN: Final = "BID_NOT_CHOSEN"
BOOKING_STARTED: Final = "BOOKING_STARTED"
BOOKING_COMPLETED: Final = "BOOKING_COMPLETED"
BOOKING_CANCELLED: Final = "BOOKING_CANCELLED"
REVIEW_POSTED: Final = "REVIEW_POSTED"
BID_WITHDRAWN: Final = "BID_WITHDRAWN"
# Support requests (ref TICKET). Written by the trigger `support_tickets_notify` in
# migrations/004_support_notifications.sql, because the team edits tickets in the Supabase
# dashboard where no app code runs. The wording lives there; keep it in step with this list.
SUPPORT_REPLY: Final = "SUPPORT_REPLY"
SUPPORT_IN_PROGRESS: Final = "SUPPORT_IN_PROGRESS"
SUPPORT_RESOLVED: Final = "SUPPORT_RESOLVED"


# --- To customers -------------------------------------------------------------------------------
def new_bid(title: str) -> str:
    return f"New offer on your job: {title}"


def direct_declined(title: str) -> str:
    return f"Your request was declined: {title}"


def booking_started(title: str) -> str:
    return f"The worker has started: {title}"


def booking_completed(title: str) -> str:
    return f"Work marked complete: {title}. Please leave a review."


def bid_withdrawn_moved(title: str) -> str:
    return f"A worker withdrew their offer because they moved to another city: {title}"


def bid_withdrawn_left(title: str) -> str:
    return f"A worker withdrew their offer because they left Karigar: {title}"


def direct_declined_left(title: str) -> str:
    return f"Your request was declined because the worker left Karigar: {title}"


def direct_declined_moved(title: str) -> str:
    return f"Your request was declined because the worker moved to another city: {title}"


def booking_cancelled_by_worker(title: str) -> str:
    return f"The worker cancelled the booking: {title}"


# --- To workers (with a Roman Urdu phrase) ------------------------------------------------------
def direct_request(title: str) -> str:
    return f"Aap ke liye naya kaam. New job request for you: {title}"


def job_cancelled(title: str) -> str:
    return f"Kaam cancel ho gaya. Job cancelled: {title}"


def bid_accepted(title: str) -> str:
    return f"Aap ki bid qabool ho gayi! Your offer was accepted: {title}"


def bid_not_chosen(title: str) -> str:
    return f"Is dafa bid qabool nahi hui. Another offer was chosen: {title}"


def booking_cancelled_by_customer(title: str) -> str:
    return f"Booking cancel ho gayi. The customer cancelled: {title}"


def review_posted(rating: int, title: str) -> str:
    return f"Naya review mila. You got {rating} stars for: {title}"
