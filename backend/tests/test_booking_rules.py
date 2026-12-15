"""F5 to F8 rules that need no database: request models, the transition table, templates."""

import pytest
from pydantic import ValidationError

from app.schemas.bids import BidIn
from app.schemas.bookings import ReviewIn, StatusChangeIn
from app.services import notification_templates as tpl
from app.services.bookings import TRANSITIONS, _invalid_move, allowed_actions, role_of


def test_req_bid_1_bid_in_accepts_valid_input_and_drops_blank_note():
    bid = BidIn(amount=1500, fee_type="FLAT", eta_minutes=60, note="  ")
    assert bid.note is None
    assert BidIn(amount=1, fee_type="HOURLY", eta_minutes=1440, note=" Ok ").note == "Ok"


@pytest.mark.parametrize("eta", [0, 15, 45, 90, 2880])
def test_tbd_4_eta_must_be_a_listed_choice(eta):  # type: ignore[no-untyped-def]
    with pytest.raises(ValidationError):
        BidIn(amount=1500, fee_type="FLAT", eta_minutes=eta)


def test_status_change_reason_rules():
    assert StatusChangeIn(status="CANCELLED", reason="  Busy  ").reason == "Busy"
    assert StatusChangeIn(status="IN_PROGRESS").reason is None
    assert StatusChangeIn(status="COMPLETED", reason="   ").reason is None  # blank = none
    for bad in (
        {"status": "CANCELLED"},
        {"status": "CANCELLED", "reason": ""},
        {"status": "AWAITING_CONFIRMATION", "reason": "Why"},
        {"status": "COMPLETED", "reason": "Why"},
        {"status": "CANCELLED", "reason": "x" * 201},
        {"status": "SCHEDULED", "extra": 1},
    ):
        with pytest.raises(ValidationError):
            StatusChangeIn.model_validate(bad)


def test_an_invalid_status_reports_only_the_status():
    with pytest.raises(ValidationError) as exc:
        StatusChangeIn.model_validate({"status": "DONE", "reason": "x"})
    assert [e["loc"] for e in exc.value.errors()] == [("status",)]


def test_review_in_rules():
    assert ReviewIn(rating=5, comment=" ").comment is None
    for bad in ({"rating": 0}, {"rating": 6}, {"rating": 3, "comment": "x" * 501}):
        with pytest.raises(ValidationError):
            ReviewIn.model_validate(bad)


def test_br_8_transition_table_has_exactly_six_moves():
    assert set(TRANSITIONS) == {
        ("SCHEDULED", "IN_PROGRESS"),
        ("IN_PROGRESS", "AWAITING_CONFIRMATION"),
        ("AWAITING_CONFIRMATION", "COMPLETED"),
        ("AWAITING_CONFIRMATION", "IN_PROGRESS"),
        ("SCHEDULED", "CANCELLED"),
        ("IN_PROGRESS", "CANCELLED"),
    }


@pytest.mark.parametrize(
    ("status", "role", "expected"),
    [
        ("SCHEDULED", "WORKER", ["IN_PROGRESS", "CANCELLED"]),
        ("SCHEDULED", "CUSTOMER", ["CANCELLED"]),
        ("IN_PROGRESS", "WORKER", ["AWAITING_CONFIRMATION", "CANCELLED"]),
        ("IN_PROGRESS", "CUSTOMER", ["CANCELLED"]),
        ("AWAITING_CONFIRMATION", "WORKER", []),
        ("AWAITING_CONFIRMATION", "CUSTOMER", ["COMPLETED", "IN_PROGRESS"]),
        ("COMPLETED", "WORKER", []),
        ("CANCELLED", "CUSTOMER", []),
    ],
)
def test_allowed_actions(status, role, expected):  # type: ignore[no-untyped-def]
    assert allowed_actions(status, role) == expected


@pytest.mark.parametrize(
    ("current", "target", "words"),
    [
        ("COMPLETED", "CANCELLED", "already completed"),
        ("CANCELLED", "IN_PROGRESS", "cancelled"),
        ("IN_PROGRESS", "SCHEDULED", "go back"),
        ("IN_PROGRESS", "IN_PROGRESS", "already started"),
        ("SCHEDULED", "COMPLETED", "Start the work"),
        ("SCHEDULED", "AWAITING_CONFIRMATION", "Start the work"),
        ("IN_PROGRESS", "COMPLETED", "worker has to"),
        ("AWAITING_CONFIRMATION", "AWAITING_CONFIRMATION", "already marked"),
        ("AWAITING_CONFIRMATION", "CANCELLED", "no longer be cancelled"),
    ],
)
def test_invalid_moves_explain_themselves(current, target, words):  # type: ignore[no-untyped-def]
    err = _invalid_move(current, target)
    assert err.status_code == 409 and err.code == "INVALID_TRANSITION" and words in err.message


def test_role_of():
    row = {"customer_id": 1, "worker_id": 2}
    assert (role_of(row, 1), role_of(row, 2), role_of(row, 3)) == ("CUSTOMER", "WORKER", None)


def test_worker_messages_carry_roman_urdu():
    phrases = {
        tpl.direct_request("Fix tap"): "naya kaam",
        tpl.job_cancelled("Fix tap"): "cancel ho gaya",
        tpl.bid_accepted("Fix tap"): "qabool ho gayi",
        tpl.bid_not_chosen("Fix tap"): "qabool nahi hui",
        tpl.bid_declined("Fix tap"): "mana kar di",
        tpl.price_request(4000, "Fix tap"): "kam rate",
        tpl.booking_cancelled_by_customer("Fix tap"): "cancel ho gayi",
        tpl.booking_not_done("Fix tap"): "abhi baqi",
        tpl.booking_confirmed("Fix tap"): "mukammal",
        tpl.booking_reopened_worker("Fix tap"): "dobara jaari",
        tpl.review_posted(5, "Fix tap"): "review mila",
    }
    for message, phrase in phrases.items():
        assert phrase in message and "Fix tap" in message


def test_account_update_takes_only_a_valid_city():
    from app.schemas.auth import AccountUpdateIn

    assert AccountUpdateIn(city_id=3).city_id == 3
    for bad in ({}, {"city_id": 0}, {"city_id": 3, "email": "x@y.pk"}):
        with pytest.raises(ValidationError):
            AccountUpdateIn.model_validate(bad)
