"""F4 end to end: post, my jobs, detail, cancel, feed, decline (REQ-JOB-1 to 10)."""

import asyncio

import pytest

from tests.factories import (
    ELECTRICIAN,
    ISLAMABAD,
    LAHORE,
    PLUMBER,
    add_bid,
    job_payload,
    post_job,
    register,
    sql,
    worker,
)

pytestmark = pytest.mark.db


def _notifications(url: str, user_id: int) -> list[tuple]:
    return sql(
        url,
        "SELECT type, ref_type, ref_id FROM notifications WHERE user_id = %s ORDER BY 1",
        user_id,
    )


# --- Posting (REQ-JOB-1, 2, 4) -------------------------------------------------------------------


async def test_req_job_1_2_post_public_job(db_client):
    c = await register(db_client)
    job = await post_job(db_client, c, title="  Kitchen tap leaking  ")
    assert job["status"] == "OPEN"
    assert job["title"] == "Kitchen tap leaking"
    assert job["category"]["name_en"] == "Plumber" and job["category"]["icon_key"] == "droplets"
    assert job["city"] == {"city_id": ISLAMABAD, "name": "Islamabad"}
    assert job["is_owner"] is True and job["bid_count"] == 0 and job["has_bid"] is False
    assert job["address_detail"] == "House 12, Street 30"  # the owner sees it
    assert job["customer"]["user_id"] == c.user_id and job["target_worker"] is None


async def test_req_job_1_optional_fields_may_be_left_out(db_client):
    c = await register(db_client)
    payload = job_payload()
    del payload["address_detail"], payload["budget"]
    res = await db_client.post("/api/jobs", headers=c.headers, json=payload)
    assert res.status_code == 201
    assert res.json()["budget"] is None and res.json()["address_detail"] is None


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"title": "Fix"}, "title"),
        ({"title": "x" * 101}, "title"),
        ({"description": "Too short"}, "description"),
        ({"description": "x" * 1001}, "description"),
        ({"area": ""}, "area"),
        ({"area": "x" * 81}, "area"),
        ({"address_detail": "x" * 201}, "address_detail"),
        ({"budget": 0}, "budget"),
        ({"budget": 99.5}, "budget"),
        ({"visibility": "PRIVATE"}, "visibility"),
        ({"category_id": None}, "category_id"),
        ({"visibility": "DIRECT"}, "_"),
        ({"target_worker_id": 5}, "_"),
    ],
)
async def test_req_job_1_field_rules(db_client, overrides, field):  # type: ignore[no-untyped-def]
    c = await register(db_client)
    res = await db_client.post("/api/jobs", headers=c.headers, json=job_payload(**overrides))
    assert res.status_code == 422
    assert field in res.json()["fields"]


async def test_unknown_trade_or_city_is_a_field_error(db_client, schema):
    c = await register(db_client)
    res = await db_client.post("/api/jobs", headers=c.headers, json=job_payload(category_id=999))
    assert res.json()["code"] == "UNKNOWN_CATEGORY" and "category_id" in res.json()["fields"]
    res = await db_client.post("/api/jobs", headers=c.headers, json=job_payload(city_id=999))
    assert res.json()["code"] == "UNKNOWN_CITY" and "city_id" in res.json()["fields"]
    assert sql(schema, "SELECT count(*) FROM jobs") == [(0,)]


async def test_br_1_revised_a_worker_can_post_a_job(db_client):
    w = await worker(db_client)
    job = await post_job(db_client, w)
    assert job["customer"]["user_id"] == w.user_id


async def test_req_job_4_direct_request_notifies_target(db_client, schema):
    c = await register(db_client)
    w = await worker(db_client, {PLUMBER: 800})
    job = await post_job(db_client, c, visibility="DIRECT", target_worker_id=w.user_id)
    assert job["visibility"] == "DIRECT"
    assert job["target_worker"]["user_id"] == w.user_id
    assert _notifications(schema, w.user_id) == [("DIRECT_REQUEST", "JOB", job["job_id"])]


async def test_br_12_direct_target_must_have_the_trade_and_not_be_offline(db_client, schema):
    c = await register(db_client)
    electrician = await worker(db_client, {ELECTRICIAN: 900})
    offline = await worker(db_client, {PLUMBER: 800}, availability="OFFLINE")
    busy = await worker(db_client, {PLUMBER: 800}, availability="BUSY")

    for target in (electrician, offline):
        res = await db_client.post(
            "/api/jobs",
            headers=c.headers,
            json=job_payload(visibility="DIRECT", target_worker_id=target.user_id),
        )
        assert res.status_code == 409 and res.json()["code"] == "TARGET_UNAVAILABLE"
        assert "target_worker_id" in res.json()["fields"]
    assert sql(schema, "SELECT count(*) FROM jobs") == [(0,)]

    await post_job(db_client, c, visibility="DIRECT", target_worker_id=busy.user_id)  # BUSY is ok


async def test_br_12_direct_target_must_be_in_the_jobs_city(db_client, schema):
    c = await register(db_client)
    lahori = await worker(db_client, {PLUMBER: 800}, city_id=LAHORE)
    res = await db_client.post(
        "/api/jobs",
        headers=c.headers,
        json=job_payload(visibility="DIRECT", target_worker_id=lahori.user_id),  # Islamabad job
    )
    assert res.status_code == 409 and res.json()["code"] == "TARGET_UNAVAILABLE"
    assert res.json()["fields"] == {"target_worker_id": "This worker works in Lahore"}
    assert sql(schema, "SELECT count(*) FROM jobs") == [(0,)]
    # The customer's own city does not matter; the job's city does.
    await post_job(
        db_client, c, city_id=LAHORE, visibility="DIRECT", target_worker_id=lahori.user_id
    )


async def test_br_1_no_direct_request_to_yourself_or_a_non_worker(db_client):
    w = await worker(db_client)
    customer = await register(db_client)
    res = await db_client.post(
        "/api/jobs",
        headers=w.headers,
        json=job_payload(visibility="DIRECT", target_worker_id=w.user_id),
    )
    assert res.status_code == 422 and res.json()["code"] == "OWN_ACCOUNT"
    res = await db_client.post(
        "/api/jobs",
        headers=w.headers,
        json=job_payload(visibility="DIRECT", target_worker_id=customer.user_id),
    )
    assert res.status_code == 422 and res.json()["code"] == "UNKNOWN_WORKER"


# --- My jobs (REQ-JOB-7) ------------------------------------------------------------------------


async def test_req_job_7_my_jobs_newest_first_with_bid_count(db_client, schema):
    c = await register(db_client)
    other = await register(db_client)
    first = await post_job(db_client, c, title="First job here")
    second = await post_job(db_client, c, title="Second job here")
    await post_job(db_client, other, title="Not mine at all")
    w1, w2 = await worker(db_client), await worker(db_client)
    add_bid(schema, first["job_id"], w1.user_id)
    add_bid(schema, first["job_id"], w2.user_id)

    res = await db_client.get("/api/jobs/mine", headers=c.headers)
    assert res.status_code == 200
    body = res.json()
    assert [j["job_id"] for j in body["items"]] == [second["job_id"], first["job_id"]]
    assert [j["bid_count"] for j in body["items"]] == [0, 2]
    assert body["has_more"] is False


async def test_my_jobs_are_paginated(db_client):
    c = await register(db_client)
    for i in range(3):
        await post_job(db_client, c, title=f"Job number {i}")
    page1 = (await db_client.get("/api/jobs/mine?size=2", headers=c.headers)).json()
    page2 = (await db_client.get("/api/jobs/mine?size=2&page=2", headers=c.headers)).json()
    assert (len(page1["items"]), page1["has_more"]) == (2, True)
    assert (len(page2["items"]), page2["has_more"]) == (1, False)
    assert (await db_client.get("/api/jobs/mine?size=21", headers=c.headers)).status_code == 422


# --- Feed (REQ-JOB-3, REQ-BID-8, BR-3) ----------------------------------------------------------


async def test_req_job_3_feed_shows_only_matching_open_jobs(db_client):
    c = await register(db_client)
    w = await worker(db_client, {PLUMBER: 800})
    other_worker = await worker(db_client, {PLUMBER: 800})

    match = await post_job(db_client, c, title="Matching plumber job")
    await post_job(db_client, c, title="Wrong trade job", category_id=ELECTRICIAN)
    await post_job(db_client, c, title="Wrong city job", city_id=LAHORE)
    cancelled = await post_job(db_client, c, title="Cancelled plumber job")
    await db_client.post(f"/api/jobs/{cancelled['job_id']}/cancel", headers=c.headers)
    await post_job(db_client, w, title="My own plumber job")  # BR-1 revised: not in my feed
    direct_to_me = await post_job(
        db_client, c, title="Direct to me", visibility="DIRECT", target_worker_id=w.user_id
    )
    await post_job(
        db_client,
        c,
        title="Direct to other",
        visibility="DIRECT",
        target_worker_id=other_worker.user_id,
    )

    res = await db_client.get("/api/jobs/feed", headers=w.headers)
    assert res.status_code == 200
    items = res.json()["items"]
    assert [j["job_id"] for j in items] == [direct_to_me["job_id"], match["job_id"]]  # newest first
    assert all(j["address_detail"] is None for j in items)  # BR-10
    assert all(j["bid_count"] is None and j["is_owner"] is False for j in items)  # BR-5


async def test_feed_filter_pagination_and_bid_flag(db_client, schema):
    c = await register(db_client)
    w = await worker(db_client, {PLUMBER: 800, ELECTRICIAN: 900})
    plumb = await post_job(db_client, c, title="Plumber job one")
    elec = await post_job(db_client, c, title="Electric job one", category_id=ELECTRICIAN)
    add_bid(schema, plumb["job_id"], w.user_id)

    only_elec = (
        await db_client.get(f"/api/jobs/feed?category_id={ELECTRICIAN}", headers=w.headers)
    ).json()
    assert [j["job_id"] for j in only_elec["items"]] == [elec["job_id"]]
    page = (await db_client.get("/api/jobs/feed?size=1", headers=w.headers)).json()
    assert len(page["items"]) == 1 and page["has_more"] is True
    everything = (await db_client.get("/api/jobs/feed", headers=w.headers)).json()["items"]
    assert {j["job_id"]: j["has_bid"] for j in everything} == {
        plumb["job_id"]: True,
        elec["job_id"]: False,
    }


async def test_feed_needs_worker_mode(db_client):
    c = await register(db_client)
    res = await db_client.get("/api/jobs/feed", headers=c.headers)
    assert res.status_code == 403 and res.json()["code"] == "NOT_A_WORKER"


# --- Detail (REQ-JOB-4, REQ-JOB-9, BR-5, BR-10) -------------------------------------------------


async def test_detail_visibility_and_hidden_address(db_client):
    c = await register(db_client)
    matching = await worker(db_client, {PLUMBER: 800})
    wrong_trade = await worker(db_client, {ELECTRICIAN: 800})
    stranger = await register(db_client)
    job = await post_job(db_client, c)
    url = f"/api/jobs/{job['job_id']}"

    own = (await db_client.get(url, headers=c.headers)).json()
    assert own["address_detail"] == "House 12, Street 30" and own["bid_count"] == 0

    seen = await db_client.get(url, headers=matching.headers)
    assert seen.status_code == 200
    assert seen.json()["address_detail"] is None and seen.json()["bid_count"] is None

    for acc in (wrong_trade, stranger):
        res = await db_client.get(url, headers=acc.headers)
        assert res.status_code == 404 and res.json()["code"] == "JOB_NOT_FOUND"
    assert (await db_client.get("/api/jobs/999999", headers=c.headers)).status_code == 404


async def test_req_job_4_direct_job_visible_only_to_customer_and_target(db_client):
    c = await register(db_client)
    target = await worker(db_client)
    other = await worker(db_client)  # same trade and city, but not the target
    job = await post_job(db_client, c, visibility="DIRECT", target_worker_id=target.user_id)
    url = f"/api/jobs/{job['job_id']}"
    assert (await db_client.get(url, headers=target.headers)).status_code == 200
    assert (await db_client.get(url, headers=other.headers)).status_code == 404


async def test_bidder_still_sees_job_after_it_closes(db_client, schema):
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c)
    add_bid(schema, job["job_id"], w.user_id)
    await db_client.post(f"/api/jobs/{job['job_id']}/cancel", headers=c.headers)
    res = await db_client.get(f"/api/jobs/{job['job_id']}", headers=w.headers)
    assert res.status_code == 200 and res.json()["status"] == "CANCELLED"


# --- Cancel (REQ-JOB-6) -------------------------------------------------------------------------


async def test_req_job_6_cancel_rejects_pending_bids_and_notifies(db_client, schema):
    c = await register(db_client)
    w1, w2 = await worker(db_client), await worker(db_client)
    job = await post_job(db_client, c)
    add_bid(schema, job["job_id"], w1.user_id)
    add_bid(schema, job["job_id"], w2.user_id)

    res = await db_client.post(f"/api/jobs/{job['job_id']}/cancel", headers=c.headers)
    assert res.status_code == 200
    assert res.json()["status"] == "CANCELLED" and res.json()["cancel_note"] is None
    assert sql(schema, "SELECT DISTINCT status FROM bids") == [("REJECTED",)]
    for w in (w1, w2):
        assert _notifications(schema, w.user_id) == [("JOB_CANCELLED", "JOB", job["job_id"])]


async def test_cancel_is_owner_only_and_only_while_open(db_client):
    c = await register(db_client)
    other = await register(db_client)
    job = await post_job(db_client, c)
    url = f"/api/jobs/{job['job_id']}/cancel"
    res = await db_client.post(url, headers=other.headers)
    assert res.status_code == 403 and res.json()["code"] == "NOT_OWNER"
    assert (await db_client.post(url, headers=c.headers)).status_code == 200
    res = await db_client.post(url, headers=c.headers)
    assert res.status_code == 409 and res.json()["code"] == "JOB_NOT_OPEN"
    assert (await db_client.post("/api/jobs/999999/cancel", headers=c.headers)).status_code == 404


async def test_cancelling_a_direct_request_tells_the_target(db_client, schema):
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c, visibility="DIRECT", target_worker_id=w.user_id)
    await db_client.post(f"/api/jobs/{job['job_id']}/cancel", headers=c.headers)
    assert ("JOB_CANCELLED", "JOB", job["job_id"]) in _notifications(schema, w.user_id)


async def test_simultaneous_cancels_succeed_once(db_client):
    c = await register(db_client)
    job = await post_job(db_client, c)
    url = f"/api/jobs/{job['job_id']}/cancel"
    results = await asyncio.gather(*[db_client.post(url, headers=c.headers) for _ in range(4)])
    assert sorted(r.status_code for r in results) == [200, 409, 409, 409]


# --- Decline (REQ-JOB-5) ------------------------------------------------------------------------


async def test_req_job_5_target_declines_direct_request(db_client, schema):
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c, visibility="DIRECT", target_worker_id=w.user_id)
    add_bid(schema, job["job_id"], w.user_id)

    res = await db_client.post(
        f"/api/jobs/{job['job_id']}/decline", headers=w.headers, json={"note": "Away this week"}
    )
    assert res.status_code == 200
    assert res.json()["status"] == "CANCELLED" and res.json()["cancel_note"] == "Away this week"
    assert sql(schema, "SELECT status FROM bids") == [("REJECTED",)]  # decided in section 9
    assert _notifications(schema, c.user_id) == [("DIRECT_DECLINED", "JOB", job["job_id"])]
    # The feed no longer shows it, and declining again is a state conflict.
    assert (await db_client.get("/api/jobs/feed", headers=w.headers)).json()["items"] == []
    again = await db_client.post(f"/api/jobs/{job['job_id']}/decline", headers=w.headers)
    assert again.status_code == 409


async def test_decline_without_a_note_gets_a_default_one(db_client):
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c, visibility="DIRECT", target_worker_id=w.user_id)
    res = await db_client.post(f"/api/jobs/{job['job_id']}/decline", headers=w.headers)
    assert res.json()["cancel_note"] == "The worker declined this request."


async def test_only_the_target_can_decline(db_client):
    c = await register(db_client)
    target = await worker(db_client)
    other = await worker(db_client)
    direct = await post_job(db_client, c, visibility="DIRECT", target_worker_id=target.user_id)
    public = await post_job(db_client, c)

    res = await db_client.post(f"/api/jobs/{direct['job_id']}/decline", headers=other.headers)
    assert res.status_code == 404  # cannot even see it
    res = await db_client.post(f"/api/jobs/{public['job_id']}/decline", headers=other.headers)
    assert res.status_code == 403 and res.json()["code"] == "NOT_TARGET"
    res = await db_client.post(f"/api/jobs/{direct['job_id']}/decline", headers=c.headers)
    assert res.status_code == 403 and res.json()["code"] == "NOT_A_WORKER"


async def test_decline_note_is_limited(db_client):
    c = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, c, visibility="DIRECT", target_worker_id=w.user_id)
    res = await db_client.post(
        f"/api/jobs/{job['job_id']}/decline", headers=w.headers, json={"note": "x" * 201}
    )
    assert res.status_code == 422
