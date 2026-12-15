"""Deleting an account on request (TBD-6): the person goes, finished bookings and reviews stay."""

import psycopg
import pytest

from app.core.errors import Conflict, NotFound
from app.services.accounts import LEFT_NOTE, Deletion, delete_account
from tests.factories import (
    PLUMBER,
    Account,
    booked,
    job_payload,
    notifications,
    place_bid,
    post_job,
    register,
    sql,
    worker,
)

pytestmark = pytest.mark.db


def _email(url: str, acc: Account) -> str:
    return sql(url, "SELECT email FROM users WHERE user_id = %s", acc.user_id)[0][0]


async def _delete(db_app, schema, acc: Account, **options: bool) -> Deletion:
    return await delete_account(db_app.state.db, _email(schema, acc), **options)


async def test_tbd_6_deletion_scrubs_the_person(db_app, db_client, schema):
    acc = await worker(db_client)
    await db_client.put("/api/workers/me", headers=acc.headers, json={"bio": "Call 0300 1234567"})
    await post_job(db_client, acc)
    other = await register(db_client)
    seen = await post_job(db_client, other)
    await db_client.put(f"/api/saved-jobs/{seen['job_id']}", headers=acc.headers)
    await db_client.post(
        "/api/support/tickets",
        headers=acc.headers,
        json={"topic": "ACCOUNT", "subject": "Delete me", "message": "Please delete my account."},
    )

    done = await _delete(db_app, schema, acc)

    assert (done.user_id, done.jobs_cancelled) == (acc.user_id, 1)
    me = acc.user_id
    assert sql(
        schema, "SELECT full_name, email, phone, deleted_at IS NULL FROM users WHERE user_id=%s", me
    ) == [("Deleted user", f"deleted-{me}@deleted.invalid", None, False)]
    assert sql(
        schema, "SELECT bio, availability::text FROM worker_profiles WHERE user_id = %s", me
    ) == [("", "OFFLINE")]
    assert sql(schema, "SELECT address_detail FROM jobs WHERE customer_id = %s", me) == [(None,)]
    for table, column in (
        ("worker_skills", "worker_id"),
        ("saved_jobs", "worker_id"),
        ("notifications", "user_id"),
        ("support_tickets", "user_id"),
    ):
        assert sql(schema, f"SELECT 1 FROM {table} WHERE {column} = %s", me) == []  # noqa: S608
    assert (await db_client.get(f"/api/workers/{me}", headers=other.headers)).status_code == 404


async def test_tbd_6_old_password_and_old_token_stop_working(db_app, db_client, schema):
    acc = await worker(db_client)
    email = _email(schema, acc)
    await _delete(db_app, schema, acc)

    login = {"email": email, "password": "karigar123"}
    assert (await db_client.post("/api/auth/login", json=login)).status_code == 401
    ticket = {"topic": "OTHER", "subject": "Hello", "message": "Is anybody there?"}
    for res in (
        await db_client.get("/api/auth/me", headers=acc.headers),
        await db_client.patch("/api/auth/me", headers=acc.headers, json={"city_id": 3}),
        await db_client.post("/api/workers/me", headers=acc.headers),
        await db_client.post("/api/jobs", headers=acc.headers, json=job_payload()),
        await db_client.post("/api/support/tickets", headers=acc.headers, json=ticket),
    ):
        assert (res.status_code, res.json()["code"]) == (401, "SESSION_EXPIRED")
    skills = {"skills": [{"category_id": PLUMBER, "hourly_rate": 500}]}
    res = await db_client.put("/api/workers/me/skills", headers=acc.headers, json=skills)
    assert res.status_code == 403
    # The e-mail address is free again.
    again = {
        "full_name": "New Person",
        "email": email,
        "phone": "03001112223",
        "password": "karigar123",
        "city_id": 1,
        "role": "CUSTOMER",
    }
    assert (await db_client.post("/api/auth/register", json=again)).status_code == 201


@pytest.mark.parametrize("side", ["customer", "worker"])
async def test_tbd_6_finished_booking_and_review_stay(db_app, db_client, schema, side):
    b = await booked(db_client, "COMPLETED")
    review = {"rating": 4, "comment": "Good work"}
    path = f"/api/bookings/{b.booking_id}"
    await db_client.post(f"{path}/review", headers=b.customer.headers, json=review)
    gone, stays = (b.customer, b.worker) if side == "customer" else (b.worker, b.customer)

    await _delete(db_app, schema, gone)

    seen = (await db_client.get(path, headers=stays.headers)).json()
    assert seen["status"] == "COMPLETED"
    assert (seen[side]["full_name"], seen[side]["phone"]) == ("Deleted user", None)
    assert seen["review"]["comment"] == "Good work"
    rating = "SELECT avg_rating, rating_count FROM worker_profiles WHERE user_id = %s"
    assert sql(schema, rating, b.worker.user_id) == [(4, 1)]
    if side == "customer":
        res = await db_client.get(f"/api/workers/{b.worker.user_id}", headers=stays.headers)
        assert res.json()["recent_reviews"][0]["customer_name"] == "Deleted user"


@pytest.mark.parametrize("status", ["SCHEDULED", "IN_PROGRESS", "AWAITING_CONFIRMATION"])
@pytest.mark.parametrize("side", ["customer", "worker"])
async def test_tbd_6_active_booking_stops_the_deletion(db_app, db_client, schema, status, side):
    b = await booked(db_client, status)
    acc = getattr(b, side)
    before = sql(schema, "SELECT * FROM users ORDER BY user_id")
    with pytest.raises(Conflict) as exc:
        await _delete(db_app, schema, acc)
    assert exc.value.code == "ACTIVE_BOOKINGS"
    assert sql(schema, "SELECT * FROM users ORDER BY user_id") == before


async def test_tbd_6_open_work_is_closed_and_the_others_are_told(db_app, db_client, schema):
    acc = await worker(db_client)
    customer = await register(db_client)
    rival = await worker(db_client)
    bid_on = (await post_job(db_client, customer))["job_id"]
    await place_bid(db_client, acc, bid_on)
    asked = await post_job(
        db_client, customer, visibility="DIRECT", target_worker_id=acc.user_id, title="Fix the sink"
    )
    own = (await post_job(db_client, acc))["job_id"]
    await place_bid(db_client, rival, own)

    done = await _delete(db_app, schema, acc)

    assert (done.jobs_cancelled, done.requests_declined, done.bids_withdrawn) == (1, 1, 1)
    jobs = dict(sql(schema, "SELECT job_id, status::text FROM jobs"))
    assert jobs == {bid_on: "OPEN", asked["job_id"]: "CANCELLED", own: "CANCELLED"}
    assert sql(schema, "SELECT cancel_note FROM jobs WHERE job_id = %s", asked["job_id"]) == [
        (LEFT_NOTE,)
    ]
    assert sql(schema, "SELECT DISTINCT status::text FROM bids") == [("REJECTED",)]
    assert notifications(schema, customer.user_id)[1:] == [
        ("BID_WITHDRAWN", "JOB", bid_on),
        ("DIRECT_DECLINED", "JOB", asked["job_id"]),
    ]
    assert notifications(schema, rival.user_id) == [("JOB_CANCELLED", "JOB", own)]


async def test_tbd_6_dry_run_reports_and_changes_nothing(db_app, db_client, schema):
    acc = await register(db_client)
    await post_job(db_client, acc)
    before = sql(schema, "SELECT * FROM users"), sql(schema, "SELECT * FROM jobs")
    done = await _delete(db_app, schema, acc, dry_run=True)
    assert done.jobs_cancelled == 1
    assert (sql(schema, "SELECT * FROM users"), sql(schema, "SELECT * FROM jobs")) == before


async def test_tbd_6_unknown_or_already_deleted_account(db_app, db_client, schema):
    acc = await register(db_client)
    email = _email(schema, acc)
    await _delete(db_app, schema, acc)
    for address in (email, "nobody@example.com", f"deleted-{acc.user_id}@deleted.invalid"):
        with pytest.raises(NotFound):
            await delete_account(db_app.state.db, address)


async def test_tbd_6_only_a_deleted_account_may_lack_a_phone(db_client, schema):
    acc = await register(db_client)
    with pytest.raises(psycopg.errors.CheckViolation):
        sql(schema, "UPDATE users SET phone = NULL WHERE user_id = %s", acc.user_id)
