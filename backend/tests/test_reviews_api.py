"""F8 reviews end to end (REQ-REV-1 to 6, BR-9, BR-13)."""

import asyncio

import pytest

from tests.factories import booked, notifications, register, sql, worker

pytestmark = pytest.mark.db


def _review(client, acc, booking_id: int, **body: object):  # type: ignore[no-untyped-def]
    return client.post(
        f"/api/bookings/{booking_id}/review", headers=acc.headers, json={"rating": 5, **body}
    )


async def test_req_rev_1_4_review_updates_rating_and_tells_worker(db_client, schema):
    b = await booked(db_client, status="COMPLETED")
    res = await _review(db_client, b.customer, b.booking_id, rating=4, comment="  Neat work ")
    assert res.status_code == 201
    review = res.json()
    assert (review["rating"], review["comment"]) == (4, "Neat work")
    assert (review["booking_id"], review["worker_id"]) == (b.booking_id, b.worker.user_id)

    profile = (
        await db_client.get(f"/api/workers/{b.worker.user_id}", headers=b.customer.headers)
    ).json()
    assert (profile["avg_rating"], profile["rating_count"]) == (4.0, 1)
    assert profile["recent_reviews"][0]["comment"] == "Neat work"
    assert profile["recent_reviews"][0]["customer_name"] == "User"  # first name only

    detail = (
        await db_client.get(f"/api/bookings/{b.booking_id}", headers=b.customer.headers)
    ).json()
    assert detail["review"]["rating"] == 4 and detail["can_review"] is False
    assert notifications(schema, b.worker.user_id)[-1] == (
        "REVIEW_POSTED",
        "REVIEW",
        review["review_id"],
    )


async def test_br_13_average_is_kept_to_two_decimals_and_shown_to_one(db_client, schema):
    w = await worker(db_client)
    for rating in (5, 4, 4):
        b = await booked(db_client, status="COMPLETED", hired=w)
        assert (
            await _review(db_client, b.customer, b.booking_id, rating=rating)
        ).status_code == 201
    assert sql(
        schema,
        "SELECT avg_rating::text, rating_count FROM worker_profiles WHERE user_id = %s",
        w.user_id,
    ) == [("4.33", 3)]
    profile = (await db_client.get(f"/api/workers/{w.user_id}", headers=w.headers)).json()
    assert (profile["avg_rating"], profile["rating_count"]) == (4.3, 3)


@pytest.mark.parametrize(
    "status", ["SCHEDULED", "IN_PROGRESS", "AWAITING_CONFIRMATION", "CANCELLED"]
)
async def test_br_9_only_a_completed_booking_can_be_reviewed(db_client, schema, status):  # type: ignore[no-untyped-def]
    b = await booked(db_client, status=status)
    res = await _review(db_client, b.customer, b.booking_id)
    assert res.status_code == 409 and res.json()["code"] == "BOOKING_NOT_COMPLETED"
    assert sql(schema, "SELECT count(*) FROM reviews") == [(0,)]


async def test_br_9_one_review_per_booking(db_client, schema):
    b = await booked(db_client, status="COMPLETED")
    assert (await _review(db_client, b.customer, b.booking_id)).status_code == 201
    res = await _review(db_client, b.customer, b.booking_id, rating=1)
    assert res.status_code == 409 and res.json()["code"] == "ALREADY_REVIEWED"
    assert sql(
        schema, "SELECT rating_count FROM worker_profiles WHERE user_id = %s", b.worker.user_id
    ) == [(1,)]


async def test_only_the_customer_can_review(db_client):
    b = await booked(db_client, status="COMPLETED")
    stranger = await register(db_client)
    res = await _review(db_client, b.worker, b.booking_id)
    assert res.status_code == 403 and res.json()["code"] == "NOT_CUSTOMER"
    res = await _review(db_client, stranger, b.booking_id)
    assert res.status_code == 404 and res.json()["code"] == "BOOKING_NOT_FOUND"
    assert (await _review(db_client, b.customer, 999999)).status_code == 404


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"rating": 0}, "rating"),
        ({"rating": 6}, "rating"),
        ({"rating": 4.5}, "rating"),
        ({"rating": None}, "rating"),
        ({"comment": "x" * 501}, "comment"),
        ({"avg_rating": 5}, "avg_rating"),
    ],
)
async def test_req_rev_2_field_rules(db_client, body, field):  # type: ignore[no-untyped-def]
    b = await booked(db_client, status="COMPLETED")
    res = await _review(db_client, b.customer, b.booking_id, **body)
    assert res.status_code == 422 and field in res.json()["fields"]


async def test_blank_comment_is_stored_as_none(db_client):
    b = await booked(db_client, status="COMPLETED")
    res = await _review(db_client, b.customer, b.booking_id, comment="   ")
    assert res.json()["comment"] is None


async def test_simultaneous_reviews_of_one_booking_store_one(db_client, schema):
    b = await booked(db_client, status="COMPLETED")
    results = await asyncio.gather(
        *[_review(db_client, b.customer, b.booking_id) for _ in range(3)]
    )
    assert sorted(r.status_code for r in results) == [201, 409, 409]
    assert sql(schema, "SELECT count(*) FROM reviews") == [(1,)]


async def test_req_rev_4_simultaneous_reviews_for_one_worker_all_count(db_client, schema):
    """Reviews from different bookings at once: the recount must see all of them."""
    w = await worker(db_client)
    jobs = [await booked(db_client, status="COMPLETED", hired=w) for _ in range(4)]
    ratings = [5, 4, 3, 2]
    results = await asyncio.gather(
        *[
            _review(db_client, b.customer, b.booking_id, rating=r)
            for b, r in zip(jobs, ratings, strict=True)
        ]
    )
    assert all(r.status_code == 201 for r in results)
    assert sql(
        schema,
        "SELECT avg_rating::text, rating_count FROM worker_profiles WHERE user_id = %s",
        w.user_id,
    ) == [("3.50", 4)]
