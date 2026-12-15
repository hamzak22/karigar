"""F6 accept and F7 booking lifecycle end to end (REQ-BOOK-1 to 7, REQ-LIFE-1 to 8,
BR-6, BR-7, BR-8, BR-10)."""

import asyncio
from datetime import datetime, timedelta

import pytest

from app import sweeper
from app.core.errors import Conflict
from app.services import bookings as service
from tests.factories import (
    accept,
    add_bid,
    booked,
    change_status,
    notifications,
    place_bid,
    post_job,
    register,
    sql,
    worker,
)

pytestmark = pytest.mark.db


# --- F6 Accept (REQ-BOOK-1 to 7) ----------------------------------------------------------------


async def test_req_book_1_3_accept_creates_booking_and_settles_bids(db_client, schema):
    c = await register(db_client)
    winner, loser1, loser2 = (
        await worker(db_client),
        await worker(db_client),
        await worker(db_client),
    )
    job = await post_job(db_client, c)
    bid = await place_bid(db_client, winner, job["job_id"], amount=1700, fee_type="HOURLY")
    await place_bid(db_client, loser1, job["job_id"])
    await place_bid(db_client, loser2, job["job_id"])

    booking = await accept(db_client, c, bid["bid_id"])
    assert booking["status"] == "SCHEDULED"
    assert (booking["agreed_price"], booking["fee_type"]) == (1700, "HOURLY")
    assert booking["my_role"] == "CUSTOMER"
    assert booking["allowed_actions"] == ["CANCELLED"]
    assert booking["can_review"] is False and booking["review"] is None
    assert booking["worker"]["user_id"] == winner.user_id
    assert booking["worker"]["phone"].startswith("+923")  # REQ-BOOK-6
    assert booking["job"]["address_detail"] == "House 12, Street 30"

    statuses = dict(sql(schema, "SELECT worker_id, status FROM bids"))
    assert statuses == {
        winner.user_id: "ACCEPTED",
        loser1.user_id: "REJECTED",
        loser2.user_id: "REJECTED",
    }
    assert sql(schema, "SELECT status FROM jobs") == [("IN_PROGRESS",)]
    assert notifications(schema, winner.user_id) == [
        ("BID_ACCEPTED", "BOOKING", booking["booking_id"])
    ]
    for loser in (loser1, loser2):
        assert notifications(schema, loser.user_id) == [("BID_NOT_CHOSEN", "JOB", job["job_id"])]


async def test_br_10_address_and_phone_only_after_booking(db_client):
    c = await register(db_client)
    w = await worker(db_client)
    loser = await worker(db_client)
    job = await post_job(db_client, c)
    url = f"/api/jobs/{job['job_id']}"
    bid = await place_bid(db_client, w, job["job_id"])
    await place_bid(db_client, loser, job["job_id"])
    before = (await db_client.get(url, headers=w.headers)).json()
    assert before["address_detail"] is None and before["booking_id"] is None

    booking = await accept(db_client, c, bid["bid_id"])
    after = (await db_client.get(url, headers=w.headers)).json()
    assert after["address_detail"] == "House 12, Street 30"
    assert after["booking_id"] == booking["booking_id"]
    own = (await db_client.get(url, headers=c.headers)).json()
    assert own["status"] == "IN_PROGRESS" and own["booking_id"] == booking["booking_id"]

    theirs = (await db_client.get(url, headers=loser.headers)).json()  # still visible: they bid
    assert theirs["address_detail"] is None and theirs["booking_id"] is None

    seen = (await db_client.get(f"/api/bookings/{booking['booking_id']}", headers=w.headers)).json()
    assert seen["my_role"] == "WORKER" and seen["customer"]["phone"].startswith("+923")
    assert seen["allowed_actions"] == ["IN_PROGRESS", "CANCELLED"]


async def test_accept_is_for_the_jobs_customer_only(db_client):
    c = await register(db_client)
    w = await worker(db_client)
    stranger = await register(db_client)
    job = await post_job(db_client, c)
    bid = await place_bid(db_client, w, job["job_id"])
    url = f"/api/bids/{bid['bid_id']}/accept"

    res = await db_client.post(url, headers=stranger.headers)  # BR-5: bid ids reveal nothing
    assert res.status_code == 404 and res.json()["code"] == "BID_NOT_FOUND"
    res = await db_client.post(url, headers=w.headers)  # the bidder knows the id
    assert res.status_code == 403 and res.json()["code"] == "NOT_OWNER"
    res = await db_client.post("/api/bids/999999/accept", headers=c.headers)
    assert res.status_code == 404


async def test_br_6_br_7_accept_only_an_open_jobs_pending_bid(db_client):
    c = await register(db_client)
    w1, w2 = await worker(db_client), await worker(db_client)
    job = await post_job(db_client, c)
    b1 = await place_bid(db_client, w1, job["job_id"])
    b2 = await place_bid(db_client, w2, job["job_id"])
    await accept(db_client, c, b1["bid_id"])

    for bid_id in (b1["bid_id"], b2["bid_id"]):  # same bid again, or a second bid: job closed
        res = await db_client.post(f"/api/bids/{bid_id}/accept", headers=c.headers)
        assert res.status_code == 409 and res.json()["code"] == "JOB_NOT_OPEN"

    cancelled = await post_job(db_client, c)
    b3 = await place_bid(db_client, w1, cancelled["job_id"])
    await db_client.post(f"/api/jobs/{cancelled['job_id']}/cancel", headers=c.headers)
    res = await db_client.post(f"/api/bids/{b3['bid_id']}/accept", headers=c.headers)
    assert res.status_code == 409


async def test_rejected_bid_on_an_open_job_cannot_be_accepted(db_client, schema):
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c)
    bid = await place_bid(db_client, w, job["job_id"])
    sql(schema, "UPDATE bids SET status = 'REJECTED' WHERE bid_id = %s", bid["bid_id"])
    res = await db_client.post(f"/api/bids/{bid['bid_id']}/accept", headers=c.headers)
    assert res.status_code == 409 and res.json()["code"] == "BID_NOT_PENDING"


async def test_req_book_4_concurrent_accepts_create_one_booking(db_client, schema):
    c = await register(db_client)
    job = await post_job(db_client, c)
    bid_ids = [
        add_bid(schema, job["job_id"], (await register(db_client, "WORKER")).user_id)
        for _ in range(20)
    ]
    results = await asyncio.gather(
        *[db_client.post(f"/api/bids/{b}/accept", headers=c.headers) for b in bid_ids]
    )
    codes = [r.status_code for r in results]
    assert codes.count(201) == 1 and codes.count(409) == 19
    assert sql(schema, "SELECT count(*) FROM bookings") == [(1,)]
    assert sql(schema, "SELECT status, count(*) FROM bids GROUP BY 1 ORDER BY 1") == [
        ("ACCEPTED", 1),
        ("REJECTED", 19),
    ]


# --- F7 Detail and list (REQ-BOOK-6, REQ-LIFE-8) -----------------------------------------------


async def test_booking_is_visible_only_to_its_two_parties(db_client):
    b = await booked(db_client)
    stranger = await worker(db_client)
    url = f"/api/bookings/{b.booking_id}"
    for acc in (b.customer, b.worker):
        assert (await db_client.get(url, headers=acc.headers)).status_code == 200
    res = await db_client.get(url, headers=stranger.headers)
    assert res.status_code == 404 and res.json()["code"] == "BOOKING_NOT_FOUND"
    res = await change_status(db_client, stranger, b.booking_id, "IN_PROGRESS")
    assert res.status_code == 404
    assert (
        await db_client.get("/api/bookings/999999", headers=b.customer.headers)
    ).status_code == 404


async def test_req_life_8_my_bookings_on_both_sides(db_client):
    me = await worker(db_client)  # hired on one job, and hiring on another (BR-1 revised)
    as_worker = await booked(db_client, hired=me)
    as_customer = await booked(db_client, customer=me, status="COMPLETED")

    async def ids(query: str = "") -> list[int]:
        res = await db_client.get("/api/bookings" + query, headers=me.headers)
        assert res.status_code == 200
        return [b["booking_id"] for b in res.json()["items"]]

    assert await ids() == [as_customer.booking_id, as_worker.booking_id]  # newest first
    assert await ids("?side=WORKER") == [as_worker.booking_id]
    assert await ids("?side=CUSTOMER") == [as_customer.booking_id]
    assert await ids("?status=COMPLETED") == [as_customer.booking_id]
    assert await ids("?side=WORKER&status=COMPLETED") == []
    page = (await db_client.get("/api/bookings?size=1", headers=me.headers)).json()
    assert len(page["items"]) == 1 and page["has_more"] is True
    roles = {
        b["booking_id"]: b["my_role"]
        for b in (await db_client.get("/api/bookings", headers=me.headers)).json()["items"]
    }
    assert roles == {as_worker.booking_id: "WORKER", as_customer.booking_id: "CUSTOMER"}
    bad = await db_client.get("/api/bookings?side=BOTH", headers=me.headers)
    assert bad.status_code == 422


# --- F7 Lifecycle (BR-8, REQ-LIFE-1 to 7) -------------------------------------------------------


async def test_req_life_1_2_3_start_mark_done_confirm(db_client, schema):
    b = await booked(db_client)
    res = await change_status(db_client, b.worker, b.booking_id, "IN_PROGRESS")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "IN_PROGRESS" and body["started_at"] is not None
    assert body["allowed_actions"] == ["AWAITING_CONFIRMATION", "CANCELLED"]
    assert sql(schema, "SELECT status FROM jobs") == [("IN_PROGRESS",)]

    # The worker alone cannot complete it: it waits for the customer.
    res = await change_status(db_client, b.worker, b.booking_id, "AWAITING_CONFIRMATION")
    body = res.json()
    assert body["status"] == "AWAITING_CONFIRMATION" and body["completed_at"] is None
    waits = datetime.fromisoformat(body["confirm_by"]) - datetime.fromisoformat(body["done_at"])
    assert waits == timedelta(hours=48)
    assert body["allowed_actions"] == []
    assert sql(schema, "SELECT status FROM jobs") == [("IN_PROGRESS",)]

    res = await change_status(db_client, b.customer, b.booking_id, "COMPLETED")
    body = res.json()
    assert body["status"] == "COMPLETED" and body["completed_at"] is not None
    assert body["confirm_by"] is None and body["allowed_actions"] == []
    assert body["can_review"] is True
    assert sql(schema, "SELECT status FROM jobs") == [("COMPLETED",)]  # REQ-LIFE-6
    assert notifications(schema, b.worker.user_id)[-1] == (
        "BOOKING_CONFIRMED",
        "BOOKING",
        b.booking_id,
    )
    assert notifications(schema, b.customer.user_id)[-2:] == [
        ("BOOKING_STARTED", "BOOKING", b.booking_id),
        ("BOOKING_DONE", "BOOKING", b.booking_id),
    ]


async def test_customer_sends_unfinished_work_back(db_client, schema):
    b = await booked(db_client, status="AWAITING_CONFIRMATION")
    res = await change_status(db_client, b.customer, b.booking_id, "IN_PROGRESS")
    assert res.status_code == 422
    assert res.json()["fields"] == {"reason": "Please say what is not finished"}

    res = await change_status(db_client, b.customer, b.booking_id, "IN_PROGRESS", " Still leaks ")
    body = res.json()
    assert (body["status"], body["not_done_reason"]) == ("IN_PROGRESS", "Still leaks")
    assert body["started_at"] == b.booking["started_at"]  # the first start is kept
    assert body["done_at"] is None and body["confirm_by"] is None
    assert notifications(schema, b.worker.user_id)[-1] == (
        "BOOKING_NOT_DONE",
        "BOOKING",
        b.booking_id,
    )
    # The worker finishes and marks it again; the 48 hours start over.
    res = await change_status(db_client, b.worker, b.booking_id, "AWAITING_CONFIRMATION")
    assert res.status_code == 200 and res.json()["confirm_by"] is not None


def _marked_done(url: str, booking_id: int, ago: str) -> None:
    sql(
        url,
        "UPDATE bookings SET done_at = now() - %s::interval WHERE booking_id = %s",
        ago,
        booking_id,
    )


async def test_req_life_4_unanswered_work_completes_after_48_hours(db_app, db_client, schema):
    late = await booked(db_client, status="AWAITING_CONFIRMATION")
    recent = await booked(db_client, status="AWAITING_CONFIRMATION")
    _marked_done(schema, late.booking_id, "48 hours 1 minute")
    _marked_done(schema, recent.booking_id, "47 hours 59 minutes")

    # Two API processes at once still complete it, and tell people, once.
    db = db_app.state.db
    assert sum(await asyncio.gather(*[service.complete_overdue(db) for _ in range(2)])) == 1
    assert await service.complete_overdue(db) == 0

    url = f"/api/bookings/{late.booking_id}"
    body = (await db_client.get(url, headers=late.customer.headers)).json()
    assert body["status"] == "COMPLETED" and body["can_review"] is True
    url = f"/api/bookings/{recent.booking_id}"
    body = (await db_client.get(url, headers=recent.customer.headers)).json()
    assert body["status"] == "AWAITING_CONFIRMATION"
    assert dict(sql(schema, "SELECT job_id, status FROM jobs")) == {
        late.job["job_id"]: "COMPLETED",
        recent.job["job_id"]: "IN_PROGRESS",
    }
    for acc, kind in ((late.customer, "BOOKING_COMPLETED"), (late.worker, "BOOKING_CONFIRMED")):
        told = notifications(schema, acc.user_id)
        assert told.count((kind, "BOOKING", late.booking_id)) == 1


async def test_overdue_bookings_are_completed_in_batches(db_app, db_client, schema):
    for _ in range(3):
        b = await booked(db_client, status="AWAITING_CONFIRMATION")
        _marked_done(schema, b.booking_id, "3 days")
    assert await service.complete_overdue(db_app.state.db, batch=2) == 3


async def test_the_running_api_completes_overdue_bookings(db_app, db_client, schema):
    b = await booked(db_client, status="AWAITING_CONFIRMATION")
    _marked_done(schema, b.booking_id, "3 days")
    sweep = asyncio.create_task(sweeper.run(db_app.state.db, every_s=0.05))
    try:
        for _ in range(100):
            await asyncio.sleep(0.05)
            if sql(schema, "SELECT status FROM bookings") == [("COMPLETED",)]:
                break
        else:
            pytest.fail("not completed")
    finally:
        sweep.cancel()


async def test_team_settles_a_disagreement(db_app, db_client, schema):
    db = db_app.state.db
    status = "SELECT b.status, j.status FROM bookings b JOIN jobs j USING (job_id)"
    b = await booked(db_client, status="AWAITING_CONFIRMATION")
    await service.settle(db, b.booking_id, "COMPLETED", dry_run=True)
    assert sql(schema, status) == [("AWAITING_CONFIRMATION", "IN_PROGRESS")]

    await service.settle(db, b.booking_id, "COMPLETED")
    assert sql(schema, status) == [("COMPLETED", "COMPLETED")]
    await service.settle(db, b.booking_id, "IN_PROGRESS")
    assert sql(schema, status) == [("IN_PROGRESS", "IN_PROGRESS")]
    for acc in (b.customer, b.worker):
        assert notifications(schema, acc.user_id)[-1][0] == "BOOKING_REOPENED"

    await service.settle(db, b.booking_id, "COMPLETED")
    res = await db_client.post(
        f"/api/bookings/{b.booking_id}/review", headers=b.customer.headers, json={"rating": 2}
    )
    assert res.status_code == 201
    with pytest.raises(Conflict) as exc:
        await service.settle(db, b.booking_id, "IN_PROGRESS")
    assert exc.value.code == "ALREADY_REVIEWED"


async def test_team_cannot_settle_a_booking_not_started(db_app, db_client):
    b = await booked(db_client)
    for target in ("COMPLETED", "IN_PROGRESS"):
        with pytest.raises(Conflict):
            await service.settle(db_app.state.db, b.booking_id, target)


async def test_req_life_7_worker_cancel_records_who_and_why(db_client, schema):
    b = await booked(db_client, status="IN_PROGRESS")
    res = await change_status(db_client, b.worker, b.booking_id, "CANCELLED", "  Fell ill  ")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "CANCELLED" and body["cancelled_at"] is not None
    assert (body["cancelled_by"], body["cancel_reason"]) == ("WORKER", "Fell ill")
    assert body["allowed_actions"] == []
    assert sql(schema, "SELECT status, cancel_note FROM jobs") == [("CANCELLED", None)]
    assert notifications(schema, b.customer.user_id)[-1] == (
        "BOOKING_CANCELLED",
        "BOOKING",
        b.booking_id,
    )


async def test_customer_cancel_tells_the_worker(db_client, schema):
    b = await booked(db_client)
    res = await change_status(db_client, b.customer, b.booking_id, "CANCELLED", "Not needed")
    assert res.json()["cancelled_by"] == "CUSTOMER"
    assert notifications(schema, b.worker.user_id)[-1] == (
        "BOOKING_CANCELLED",
        "BOOKING",
        b.booking_id,
    )


ALLOWED = {
    ("SCHEDULED", "IN_PROGRESS"): {"WORKER"},
    ("IN_PROGRESS", "AWAITING_CONFIRMATION"): {"WORKER"},
    ("AWAITING_CONFIRMATION", "COMPLETED"): {"CUSTOMER"},
    ("AWAITING_CONFIRMATION", "IN_PROGRESS"): {"CUSTOMER"},
    ("SCHEDULED", "CANCELLED"): {"WORKER", "CUSTOMER"},
    ("IN_PROGRESS", "CANCELLED"): {"WORKER", "CUSTOMER"},
}
STATUSES = ["SCHEDULED", "IN_PROGRESS", "AWAITING_CONFIRMATION", "COMPLETED", "CANCELLED"]


@pytest.mark.parametrize("role", ["WORKER", "CUSTOMER"])
@pytest.mark.parametrize("to", STATUSES)
@pytest.mark.parametrize("frm", STATUSES)
async def test_br_8_transition_table(db_client, frm, to, role):  # type: ignore[no-untyped-def]
    """All 25 from -> to pairs for both sides: only the 6 allowed moves, by the allowed side."""
    b = await booked(db_client, status=frm)
    acc = b.worker if role == "WORKER" else b.customer
    needs_reason = to == "CANCELLED" or (frm, to) == ("AWAITING_CONFIRMATION", "IN_PROGRESS")
    res = await change_status(db_client, acc, b.booking_id, to, "Reason" if needs_reason else None)
    roles = ALLOWED.get((frm, to))
    if roles is None:
        assert res.status_code == 409 and res.json()["code"] == "INVALID_TRANSITION"
    elif role in roles:
        assert res.status_code == 200 and res.json()["status"] == to
    else:
        assert res.status_code == 403 and res.json()["code"] == "NOT_ALLOWED"
    if res.status_code != 200:  # nothing changed
        after = await db_client.get(f"/api/bookings/{b.booking_id}", headers=acc.headers)
        assert after.json()["status"] == frm


@pytest.mark.parametrize(
    "body",
    [
        {"status": "CANCELLED"},
        {"status": "CANCELLED", "reason": "   "},
        {"status": "CANCELLED", "reason": "x" * 201},
        {"status": "IN_PROGRESS", "reason": "Starting now"},
        {"status": "DONE"},
        {"status": "IN_PROGRESS", "started_at": "2026-01-01T00:00:00Z"},
    ],
)
async def test_status_change_field_rules(db_client, body):  # type: ignore[no-untyped-def]
    b = await booked(db_client)
    res = await db_client.patch(
        f"/api/bookings/{b.booking_id}/status", headers=b.worker.headers, json=body
    )
    assert res.status_code == 422 and res.json()["code"] == "VALIDATION_ERROR"


async def test_cancel_reason_error_is_on_the_reason_field(db_client):
    b = await booked(db_client)
    res = await change_status(db_client, b.customer, b.booking_id, "CANCELLED")
    assert res.json()["fields"] == {"reason": "Please say why you are cancelling"}


async def test_req_life_5_simultaneous_changes_apply_once(db_client):
    b = await booked(db_client)
    results = await asyncio.gather(
        *[change_status(db_client, b.worker, b.booking_id, "IN_PROGRESS") for _ in range(4)]
    )
    assert sorted(r.status_code for r in results) == [200, 409, 409, 409]
