"""Any account changes its home city with PATCH /api/auth/me {city_id}.

A customer's city is only their default; each job keeps its own city. For a worker (BR-3,
BR-12) the new city applies at once to the feed, bidding and direct requests, and nothing is
left open in the old city: pending bids there are withdrawn and direct requests there
declined; an active booking there blocks the move.
"""

import asyncio

import pytest

from tests.factories import (
    ISLAMABAD,
    LAHORE,
    accept,
    bid_payload,
    booked,
    change_status,
    job_payload,
    notifications,
    place_bid,
    post_job,
    register,
    sql,
    worker,
)

pytestmark = pytest.mark.db

MOVED_NOTE = "The worker has moved to another city."


async def _move(client, acc, city_id: int):  # type: ignore[no-untyped-def]
    return await client.patch("/api/auth/me", headers=acc.headers, json={"city_id": city_id})


async def test_moving_changes_the_feed_and_where_the_worker_can_bid(db_client):
    c = await register(db_client)
    w = await worker(db_client)  # Islamabad, plumber
    isb = await post_job(db_client, c, title="Islamabad plumbing")
    lhr = await post_job(db_client, c, title="Lahore plumbing", city_id=LAHORE)

    res = await _move(db_client, w, LAHORE)
    assert res.status_code == 200 and res.json()["city"] == {"city_id": LAHORE, "name": "Lahore"}
    me = (await db_client.get("/api/auth/me", headers=w.headers)).json()
    assert me["city"]["city_id"] == LAHORE  # it is the account's city

    feed = (await db_client.get("/api/jobs/feed", headers=w.headers)).json()["items"]
    assert [j["job_id"] for j in feed] == [lhr["job_id"]]
    res = await db_client.post(
        f"/api/jobs/{isb['job_id']}/bids", headers=w.headers, json=bid_payload()
    )
    assert res.status_code == 403 and res.json()["code"] == "NOT_MATCHED"
    await place_bid(db_client, w, lhr["job_id"])

    res = await db_client.post(
        "/api/jobs",
        headers=c.headers,
        json=job_payload(visibility="DIRECT", target_worker_id=w.user_id),  # Islamabad job
    )
    assert res.status_code == 409 and res.json()["code"] == "TARGET_UNAVAILABLE"


async def test_moving_withdraws_bids_and_declines_requests_left_behind(db_client, schema):
    c = await register(db_client)
    w = await worker(db_client)
    rival = await worker(db_client)
    public = await post_job(db_client, c, title="Public in Islamabad")
    direct = await post_job(
        db_client, c, title="Direct in Islamabad", visibility="DIRECT", target_worker_id=w.user_id
    )
    mine = await place_bid(db_client, w, public["job_id"])
    await place_bid(db_client, rival, public["job_id"])
    await place_bid(db_client, w, direct["job_id"])

    assert (await _move(db_client, w, LAHORE)).status_code == 200

    assert sql(
        schema,
        "SELECT job_id, worker_id, status FROM bids ORDER BY bid_id",
    ) == [
        (public["job_id"], w.user_id, "REJECTED"),
        (public["job_id"], rival.user_id, "PENDING"),  # other workers' bids are untouched
        (direct["job_id"], w.user_id, "REJECTED"),
    ]
    assert sql(
        schema, "SELECT status, cancel_note FROM jobs WHERE job_id = %s", direct["job_id"]
    ) == [("CANCELLED", MOVED_NOTE)]
    assert sql(schema, "SELECT status FROM jobs WHERE job_id = %s", public["job_id"]) == [("OPEN",)]
    assert notifications(schema, c.user_id)[-2:] == [
        ("BID_WITHDRAWN", "JOB", public["job_id"]),
        ("DIRECT_DECLINED", "JOB", direct["job_id"]),
    ]
    res = await db_client.post(f"/api/bids/{mine['bid_id']}/accept", headers=c.headers)
    assert res.status_code == 409 and res.json()["code"] == "BID_NOT_PENDING"


async def test_an_active_booking_blocks_the_move(db_client, schema):
    b = await booked(db_client)  # SCHEDULED, in Islamabad
    other = await post_job(db_client, b.customer, title="Another plumbing job")
    await place_bid(db_client, b.worker, other["job_id"])

    res = await _move(db_client, b.worker, LAHORE)
    assert res.status_code == 409 and res.json()["code"] == "ACTIVE_BOOKINGS"
    assert "Islamabad" in res.json()["message"] and "city_id" in res.json()["fields"]
    # Nothing changed: same city, the other bid still pending.
    assert sql(schema, "SELECT city_id FROM users WHERE user_id = %s", b.worker.user_id) == [
        (ISLAMABAD,)
    ]
    assert ("PENDING",) in sql(schema, "SELECT status FROM bids WHERE job_id = %s", other["job_id"])

    for step in ("IN_PROGRESS", "AWAITING_CONFIRMATION"):
        assert (await change_status(db_client, b.worker, b.booking_id, step)).status_code == 200
    # Done, but the customer may still send it back.
    assert (await _move(db_client, b.worker, LAHORE)).status_code == 409
    res = await change_status(db_client, b.customer, b.booking_id, "COMPLETED")
    assert res.status_code == 200
    assert (await _move(db_client, b.worker, LAHORE)).status_code == 200  # finished: free to go


async def test_city_change_field_rules(db_client):
    w = await worker(db_client)
    res = await _move(db_client, w, 999)
    assert res.status_code == 422 and res.json()["code"] == "UNKNOWN_CITY"
    assert "city_id" in res.json()["fields"]
    res = await _move(db_client, w, 0)
    assert res.status_code == 422 and "city_id" in res.json()["fields"]
    res = await _move(db_client, w, ISLAMABAD)  # same city: nothing to do
    assert res.status_code == 200 and res.json()["city"]["city_id"] == ISLAMABAD


async def test_city_is_not_a_worker_profile_field(db_client):
    w = await worker(db_client)
    res = await db_client.put("/api/workers/me", headers=w.headers, json={"city_id": LAHORE})
    assert res.status_code == 422 and "city_id" in res.json()["fields"]


async def test_a_customer_can_change_city_and_still_post_anywhere(db_client):
    c = await register(db_client)  # Islamabad, no worker mode
    old = await post_job(db_client, c, title="Posted before moving")

    res = await _move(db_client, c, LAHORE)
    assert res.status_code == 200
    assert res.json()["city"] == {"city_id": LAHORE, "name": "Lahore"}
    assert res.json()["is_worker"] is False
    me = (await db_client.get("/api/auth/me", headers=c.headers)).json()
    assert me["city"]["city_id"] == LAHORE

    # Jobs keep their own city, before and after the move.
    job = (await db_client.get(f"/api/jobs/{old['job_id']}", headers=c.headers)).json()
    assert job["city"]["city_id"] == ISLAMABAD and job["status"] == "OPEN"
    await post_job(db_client, c, title="Back home job", city_id=ISLAMABAD)


async def test_a_customer_with_an_active_booking_can_still_move(db_client):
    b = await booked(db_client)  # the customer hired someone in Islamabad
    res = await _move(db_client, b.customer, LAHORE)
    assert res.status_code == 200
    detail = await db_client.get(f"/api/bookings/{b.booking_id}", headers=b.customer.headers)
    assert detail.json()["status"] == "SCHEDULED"  # the booking carries on


async def test_city_change_needs_a_sign_in(db_client):
    res = await db_client.patch("/api/auth/me", json={"city_id": LAHORE})
    assert res.status_code == 401


async def test_a_bid_racing_a_move_never_stays_pending_in_the_old_city(db_client, schema):
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c)  # Islamabad
    bid, move = await asyncio.gather(
        db_client.post(f"/api/jobs/{job['job_id']}/bids", headers=w.headers, json=bid_payload()),
        _move(db_client, w, LAHORE),
    )
    assert move.status_code == 200
    assert bid.status_code in (201, 403)  # placed before the move, or refused after it
    assert sql(schema, "SELECT count(*) FROM bids WHERE status = 'PENDING'") == [(0,)]


async def test_a_booking_in_the_new_city_blocks_moving_away_again(db_client):
    c = await register(db_client, city_id=LAHORE)
    w = await worker(db_client)
    assert (await _move(db_client, w, LAHORE)).status_code == 200
    job = await post_job(db_client, c, city_id=LAHORE)
    bid = await place_bid(db_client, w, job["job_id"])
    await accept(db_client, c, bid["bid_id"])
    res = await _move(db_client, w, ISLAMABAD)  # the Lahore booking would be left behind
    assert res.status_code == 409 and res.json()["code"] == "ACTIVE_BOOKINGS"
