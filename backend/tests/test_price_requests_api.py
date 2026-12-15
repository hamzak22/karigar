"""Declining a bid and agreeing on a lower price (BR-4, BR-5, BR-6, BR-7)."""

import asyncio

import psycopg
import pytest

from tests.factories import (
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


async def _bid(client, amount: int = 5000):  # type: ignore[no-untyped-def]
    """A customer, a worker and the worker's bid on the customer's job."""
    c, w = await register(client), await worker(client)
    job = await post_job(client, c)
    return c, w, await place_bid(client, w, job["job_id"], amount=amount)


def _ask(client, acc, bid, amount: int, **extra):  # type: ignore[no-untyped-def]
    url = f"/api/bids/{bid['bid_id']}/price-requests"
    return client.post(url, headers=acc.headers, json={"amount": amount, **extra})


def _answer(client, acc, bid, answer: str, **extra):  # type: ignore[no-untyped-def]
    url = f"/api/bids/{bid['bid_id']}/price-answer"
    return client.post(url, headers=acc.headers, json={"answer": answer, **extra})


def _decline(client, acc, bid):  # type: ignore[no-untyped-def]
    return client.post(f"/api/bids/{bid['bid_id']}/decline", headers=acc.headers)


async def test_worker_agrees_and_the_booking_uses_the_new_price(db_client, schema):
    c, w, bid = await _bid(db_client)
    res = await _ask(db_client, c, bid, 4000, note="  Small job  ")
    assert res.status_code == 201
    body = res.json()
    assert body["amount"] == 5000 and body["price_requests_left"] == 2
    request = body["price_request"]
    assert (request["asked"], request["note"], request["answer"]) == (4000, "Small job", None)
    assert notifications(schema, w.user_id)[-1] == ("PRICE_REQUEST", "BID", bid["bid_id"])

    mine = (await db_client.get("/api/bids/mine", headers=w.headers)).json()["items"][0]
    assert mine["price_request"]["asked"] == 4000

    res = await _answer(db_client, w, bid, "AGREED")
    assert res.status_code == 200 and res.json()["amount"] == 4000
    assert res.json()["status"] == "PENDING"  # not booked until the customer accepts
    assert notifications(schema, c.user_id)[-1] == ("PRICE_ANSWER", "JOB", bid["job_id"])
    assert (await accept(db_client, c, bid["bid_id"]))["agreed_price"] == 4000


async def test_worker_names_a_price_in_between_or_keeps_theirs(db_client):
    c, w, bid = await _bid(db_client)
    await _ask(db_client, c, bid, 4000)
    for amount in (3000, 4000, 5000, 6000):
        res = await _answer(db_client, w, bid, "NEW_PRICE", amount=amount)
        assert res.status_code == 422 and res.json()["code"] == "PRICE_OUT_OF_RANGE"
        assert "amount" in res.json()["fields"]
    res = await _answer(db_client, w, bid, "NEW_PRICE", amount=4500)
    assert res.json()["amount"] == 4500
    assert res.json()["price_request"]["old_amount"] == 5000

    await _ask(db_client, c, bid, 4200)
    res = await _answer(db_client, w, bid, "KEPT")
    assert res.json()["amount"] == 4500 and res.json()["price_request"]["answer"] == "KEPT"


async def test_three_requests_one_at_a_time(db_client, schema):
    c, w, bid = await _bid(db_client)
    for asked in (3000, 3500, 4000):
        assert (await _ask(db_client, c, bid, asked)).status_code == 201
        res = await _ask(db_client, c, bid, asked)
        assert res.status_code == 409 and res.json()["code"] == "PRICE_REQUEST_OPEN"
        assert (await _answer(db_client, w, bid, "KEPT")).status_code == 200
    res = await _ask(db_client, c, bid, 4500)
    assert res.status_code == 409 and res.json()["code"] == "PRICE_REQUEST_LIMIT"
    rounds = sql(schema, "SELECT round, asked, answer FROM bid_price_requests ORDER BY round")
    assert rounds == [(1, 3000, "KEPT"), (2, 3500, "KEPT"), (3, 4000, "KEPT")]
    with pytest.raises(psycopg.errors.CheckViolation):  # the database holds the limit too
        sql(
            schema,
            "INSERT INTO bid_price_requests (bid_id, round, old_amount, asked) "
            "VALUES (%s, 4, 9, 8)",
            bid["bid_id"],
        )


async def test_simultaneous_requests_and_answers_apply_once(db_client):
    c, w, bid = await _bid(db_client)
    results = await asyncio.gather(*[_ask(db_client, c, bid, 4000) for _ in range(4)])
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409]
    results = await asyncio.gather(*[_answer(db_client, w, bid, "AGREED") for _ in range(4)])
    assert sorted(r.status_code for r in results) == [200, 409, 409, 409]


async def test_the_bid_can_be_accepted_while_the_worker_decides(db_client):
    c, w, bid = await _bid(db_client)
    await _ask(db_client, c, bid, 4000)
    assert (await accept(db_client, c, bid["bid_id"]))["agreed_price"] == 5000
    res = await _answer(db_client, w, bid, "AGREED")
    assert res.status_code == 409 and res.json()["code"] == "JOB_NOT_OPEN"


async def test_price_request_field_rules(db_client):
    c, w, bid = await _bid(db_client)
    for amount, note in ((5000, ""), (5001, ""), (0, ""), (9, "x" * 201)):
        res = await _ask(db_client, c, bid, amount, note=note)
        assert res.status_code == 422 and res.json()["fields"]
    res = await _answer(db_client, w, bid, "KEPT")
    assert res.status_code == 409 and res.json()["code"] == "NO_PRICE_REQUEST"
    await _ask(db_client, c, bid, 4000)
    res = await _answer(db_client, w, bid, "NEW_PRICE")
    assert res.json()["fields"] == {"amount": "Enter your new price"}
    assert (await _answer(db_client, w, bid, "AGREED", amount=1)).status_code == 422
    assert (await _answer(db_client, w, bid, "MAYBE")).status_code == 422


async def test_br_4_a_declined_bid_is_final_but_the_job_stays_open(db_client, schema):
    c, w, bid = await _bid(db_client)
    other = await worker(db_client)
    res = await _decline(db_client, c, bid)
    assert res.status_code == 200 and res.json()["status"] == "REJECTED"
    assert notifications(schema, w.user_id)[-1] == ("BID_DECLINED", "BID", bid["bid_id"])

    job = f"/api/jobs/{bid['job_id']}"
    seen = (await db_client.get(job, headers=w.headers)).json()
    assert (seen["status"], seen["has_bid"], seen["my_bid_status"]) == ("OPEN", True, "REJECTED")
    res = await db_client.post(job + "/bids", headers=w.headers, json=bid_payload())
    assert res.status_code == 409 and res.json()["code"] == "DUPLICATE_BID"
    for res in (
        await _decline(db_client, c, bid),
        await _ask(db_client, c, bid, 4000),
        await db_client.post(f"/api/bids/{bid['bid_id']}/accept", headers=c.headers),
    ):
        assert res.status_code == 409 and res.json()["code"] == "BID_NOT_PENDING"

    # Dearer, but still in the running, so it comes first.
    better = await place_bid(db_client, other, bid["job_id"], amount=9000)
    listed = (await db_client.get(job + "/bids", headers=c.headers)).json()["items"]
    assert [b["bid_id"] for b in listed] == [better["bid_id"], bid["bid_id"]]


async def test_br_5_only_the_two_sides_can_act(db_client):
    c, w, bid = await _bid(db_client)
    rival = await worker(db_client)
    for res in (await _ask(db_client, w, bid, 4000), await _decline(db_client, w, bid)):
        assert res.status_code == 403 and res.json()["code"] == "NOT_OWNER"
    for res in (await _ask(db_client, rival, bid, 4000), await _decline(db_client, rival, bid)):
        assert res.status_code == 404 and res.json()["code"] == "BID_NOT_FOUND"
    await _ask(db_client, c, bid, 4000)
    assert (await _answer(db_client, rival, bid, "AGREED")).status_code == 404
    assert (await _answer(db_client, c, bid, "AGREED")).status_code == 403  # no worker mode


async def test_bids_waiting_for_an_answer_come_first(db_client):
    c, w, old = await _bid(db_client)
    newer = await place_bid(db_client, w, (await post_job(db_client, c))["job_id"])

    async def order() -> list[int]:
        res = await db_client.get("/api/bids/mine", headers=w.headers)
        return [b["bid_id"] for b in res.json()["items"]]

    assert await order() == [newer["bid_id"], old["bid_id"]]
    await _ask(db_client, c, old, 4000)
    assert await order() == [old["bid_id"], newer["bid_id"]]
    await _answer(db_client, w, old, "KEPT")
    assert await order() == [newer["bid_id"], old["bid_id"]]
