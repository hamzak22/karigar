"""F5 end to end: submit a bid, a job's bids, my bids (REQ-BID-1 to 8, BR-3, BR-4, BR-5)."""

import asyncio

import pytest

from tests.factories import (
    ELECTRICIAN,
    LAHORE,
    PLUMBER,
    accept,
    bid_payload,
    notifications,
    place_bid,
    post_job,
    register,
    sql,
    worker,
)

pytestmark = pytest.mark.db


# --- Submit (REQ-BID-1 to 4) ---------------------------------------------------------------------


async def test_req_bid_1_4_bid_is_pending_and_customer_is_told(db_client, schema):
    c = await register(db_client)
    w = await worker(db_client, {PLUMBER: 800})
    job = await post_job(db_client, c)

    bid = await place_bid(db_client, w, job["job_id"], amount=1800, fee_type="HOURLY", note=" Hi ")
    assert bid["status"] == "PENDING"
    assert (bid["amount"], bid["fee_type"], bid["eta_minutes"]) == (1800, "HOURLY", 60)
    assert bid["note"] == "Hi"
    assert bid["worker"]["worker_id"] == w.user_id and bid["worker"]["avg_rating"] == 0.0
    assert "phone" not in bid["worker"]  # BR-10
    assert notifications(schema, c.user_id) == [("NEW_BID", "JOB", job["job_id"])]

    seen = (await db_client.get(f"/api/jobs/{job['job_id']}", headers=w.headers)).json()
    assert seen["has_bid"] is True
    own = (await db_client.get(f"/api/jobs/{job['job_id']}", headers=c.headers)).json()
    assert own["bid_count"] == 1


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"amount": 0}, "amount"),
        ({"amount": -5}, "amount"),
        ({"amount": 10_000_001}, "amount"),
        ({"amount": 99.5}, "amount"),
        ({"fee_type": "DAILY"}, "fee_type"),
        ({"eta_minutes": 45}, "eta_minutes"),  # TBD-4
        ({"eta_minutes": None}, "eta_minutes"),
        ({"note": "x" * 201}, "note"),
        ({"status": "ACCEPTED"}, "status"),  # REQ-BID-4: the client cannot set it
    ],
)
async def test_req_bid_1_field_rules(db_client, schema, overrides, field):  # type: ignore[no-untyped-def]
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c)
    res = await db_client.post(
        f"/api/jobs/{job['job_id']}/bids", headers=w.headers, json=bid_payload(**overrides)
    )
    assert res.status_code == 422
    assert field in res.json()["fields"]
    assert sql(schema, "SELECT count(*) FROM bids") == [(0,)]


async def test_blank_note_is_stored_as_none(db_client):
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c)
    assert (await place_bid(db_client, w, job["job_id"], note="   "))["note"] is None


async def test_br_4_second_bid_is_a_conflict(db_client, schema):
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c)
    await place_bid(db_client, w, job["job_id"])
    res = await db_client.post(
        f"/api/jobs/{job['job_id']}/bids", headers=w.headers, json=bid_payload(amount=900)
    )
    assert res.status_code == 409 and res.json()["code"] == "DUPLICATE_BID"
    assert sql(schema, "SELECT amount FROM bids") == [(1500,)]


async def test_br_4_simultaneous_bids_store_one(db_client, schema):
    """The service check can race; the one_bid_per_worker constraint still holds (409)."""
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c)
    url = f"/api/jobs/{job['job_id']}/bids"
    results = await asyncio.gather(
        *[db_client.post(url, headers=w.headers, json=bid_payload()) for _ in range(5)]
    )
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409, 409]
    assert {r.json()["code"] for r in results if r.status_code == 409} == {"DUPLICATE_BID"}
    assert sql(schema, "SELECT count(*) FROM bids") == [(1,)]


async def test_br_3_public_job_needs_the_workers_city_and_trade(db_client):
    c = await register(db_client)
    elsewhere = await worker(db_client, {PLUMBER: 800}, city_id=LAHORE)
    wrong_trade = await worker(db_client, {ELECTRICIAN: 800})
    job = await post_job(db_client, c)
    for w in (elsewhere, wrong_trade):
        res = await db_client.post(
            f"/api/jobs/{job['job_id']}/bids", headers=w.headers, json=bid_payload()
        )
        assert res.status_code == 403 and res.json()["code"] == "NOT_MATCHED"


async def test_br_3_direct_job_takes_a_bid_only_from_its_target(db_client):
    c = await register(db_client)
    target = await worker(db_client)
    other = await worker(db_client)  # same city and trade
    job = await post_job(db_client, c, visibility="DIRECT", target_worker_id=target.user_id)
    res = await db_client.post(
        f"/api/jobs/{job['job_id']}/bids", headers=other.headers, json=bid_payload()
    )
    assert res.status_code == 404 and res.json()["code"] == "JOB_NOT_FOUND"
    await place_bid(db_client, target, job["job_id"])


async def test_br_1_no_bid_on_your_own_job(db_client, schema):
    w = await worker(db_client)
    job = await post_job(db_client, w)
    res = await db_client.post(
        f"/api/jobs/{job['job_id']}/bids", headers=w.headers, json=bid_payload()
    )
    assert res.status_code == 422 and res.json()["code"] == "OWN_JOB"
    assert sql(schema, "SELECT count(*) FROM bids") == [(0,)]


async def test_no_bid_on_a_closed_or_unknown_job(db_client):
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c)
    await db_client.post(f"/api/jobs/{job['job_id']}/cancel", headers=c.headers)
    res = await db_client.post(
        f"/api/jobs/{job['job_id']}/bids", headers=w.headers, json=bid_payload()
    )
    assert res.status_code == 409 and res.json()["code"] == "JOB_NOT_OPEN"
    res = await db_client.post("/api/jobs/999999/bids", headers=w.headers, json=bid_payload())
    assert res.status_code == 404


async def test_bidding_needs_worker_mode(db_client):
    c = await register(db_client)
    other = await register(db_client)
    job = await post_job(db_client, c)
    res = await db_client.post(
        f"/api/jobs/{job['job_id']}/bids", headers=other.headers, json=bid_payload()
    )
    assert res.status_code == 403 and res.json()["code"] == "NOT_A_WORKER"


# --- A job's bids (REQ-BID-5, 6, BR-5) -----------------------------------------------------------


async def test_req_bid_5_6_owner_sees_bids_sorted(db_client, schema):
    c = await register(db_client)
    cheap = await worker(db_client)
    fast = await worker(db_client)
    rated = await worker(db_client)
    job = await post_job(db_client, c)
    b_cheap = await place_bid(db_client, cheap, job["job_id"], amount=1000, eta_minutes=480)
    b_fast = await place_bid(db_client, fast, job["job_id"], amount=2000, eta_minutes=30)
    b_rated = await place_bid(db_client, rated, job["job_id"], amount=1500, eta_minutes=120)
    sql(
        schema,
        "UPDATE worker_profiles SET avg_rating = 4.67, rating_count = 3 WHERE user_id = %s",
        rated.user_id,
    )
    url = f"/api/jobs/{job['job_id']}/bids"

    async def order(query: str) -> list[int]:
        res = await db_client.get(url + query, headers=c.headers)
        assert res.status_code == 200
        return [b["bid_id"] for b in res.json()["items"]]

    assert await order("") == [b_cheap["bid_id"], b_rated["bid_id"], b_fast["bid_id"]]  # price
    assert await order("?sort=eta") == [b_fast["bid_id"], b_rated["bid_id"], b_cheap["bid_id"]]
    assert (await order("?sort=rating"))[0] == b_rated["bid_id"]

    items = (await db_client.get(url + "?sort=rating", headers=c.headers)).json()["items"]
    assert items[0]["worker"]["avg_rating"] == 4.7  # BR-13: one decimal
    page = (await db_client.get(url + "?size=2", headers=c.headers)).json()
    assert len(page["items"]) == 2 and page["has_more"] is True
    assert (await db_client.get(url + "?sort=cheapest", headers=c.headers)).status_code == 422


async def test_br_5_only_the_customer_sees_the_bids(db_client):
    c = await register(db_client)
    bidder = await worker(db_client)
    stranger = await register(db_client)
    job = await post_job(db_client, c)
    await place_bid(db_client, bidder, job["job_id"])
    url = f"/api/jobs/{job['job_id']}/bids"

    res = await db_client.get(url, headers=bidder.headers)  # can see the job, not the bids
    assert res.status_code == 403 and res.json()["code"] == "NOT_OWNER"
    res = await db_client.get(url, headers=stranger.headers)  # cannot even see the job
    assert res.status_code == 404
    assert (await db_client.get("/api/jobs/999999/bids", headers=c.headers)).status_code == 404


# --- My bids (REQ-BID-7) ------------------------------------------------------------------------


async def test_req_bid_7_my_bids_newest_first_with_status(db_client):
    c = await register(db_client)
    w = await worker(db_client)
    other = await worker(db_client)
    first = await post_job(db_client, c, title="First job here")
    second = await post_job(db_client, c, title="Second job here")
    b1 = await place_bid(db_client, w, first["job_id"])
    b2 = await place_bid(db_client, w, second["job_id"])
    await place_bid(db_client, other, first["job_id"])
    await accept(db_client, c, b1["bid_id"])

    body = (await db_client.get("/api/bids/mine", headers=w.headers)).json()
    assert [b["bid_id"] for b in body["items"]] == [b2["bid_id"], b1["bid_id"]]
    accepted = body["items"][1]
    assert accepted["status"] == "ACCEPTED" and accepted["booking_id"] is not None
    assert accepted["job"]["title"] == "First job here"
    assert accepted["job"]["status"] == "IN_PROGRESS"
    assert body["items"][0]["booking_id"] is None

    pending = (await db_client.get("/api/bids/mine?status=PENDING", headers=w.headers)).json()
    assert [b["bid_id"] for b in pending["items"]] == [b2["bid_id"]]
    rejected = (await db_client.get("/api/bids/mine?status=REJECTED", headers=other.headers)).json()
    assert [b["status"] for b in rejected["items"]] == ["REJECTED"]
    assert (await db_client.get("/api/bids/mine?status=LOST", headers=w.headers)).status_code == 422


async def test_my_bids_needs_worker_mode(db_client):
    c = await register(db_client)
    res = await db_client.get("/api/bids/mine", headers=c.headers)
    assert res.status_code == 403 and res.json()["code"] == "NOT_A_WORKER"
