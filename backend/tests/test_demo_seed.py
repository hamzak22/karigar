"""The demo data (seeds/demo.py): every state is there to show, and it can be rebuilt safely."""

import pytest

from app.core.config import get_settings
from seeds import demo
from tests.factories import Account, post_job, register, sql

pytestmark = pytest.mark.db


def _counts(url: str, table: str) -> dict[str, int]:
    return dict(sql(url, f"SELECT status::text, count(*) FROM {table} GROUP BY status"))  # noqa: S608


async def test_demo_covers_every_status(db_app, schema):
    await demo.build(db_app.state.db, get_settings())
    assert set(_counts(schema, "jobs")) == {"OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"}
    assert set(_counts(schema, "bookings")) == {
        "SCHEDULED",
        "IN_PROGRESS",
        "AWAITING_CONFIRMATION",
        "COMPLETED",
        "CANCELLED",
    }
    assert set(_counts(schema, "bids")) >= {"PENDING", "ACCEPTED"}
    rated = sql(schema, "SELECT count(*) FROM worker_profiles WHERE rating_count > 0")[0][0]
    assert rated >= 6


async def test_demo_accounts_can_sign_in(db_app, db_client):
    await demo.build(db_app.state.db, get_settings(), "another-pass1")
    res = await db_client.post(
        "/api/auth/login",
        json={"email": "bilal.demo@example.com", "password": "another-pass1"},
    )
    assert res.status_code == 200
    assert res.json()["user"]["is_worker"]


async def test_demo_reset_leaves_real_accounts_alone(db_app, db_client, schema):
    db = db_app.state.db
    await demo.build(db, get_settings())
    real = await register(db_client)
    job = await post_job(db_client, real)
    await demo.remove(db)
    assert not await demo.exists(db)
    assert sql(schema, "SELECT user_id FROM users") == [(real.user_id,)]
    assert sql(schema, "SELECT job_id FROM jobs") == [(job["job_id"],)]
    await demo.build(db, get_settings())  # and it can be added again


async def test_demo_reset_stops_when_a_real_account_is_involved(db_app, db_client, schema):
    db = db_app.state.db
    await demo.build(db, get_settings())
    real: Account = await register(db_client)
    bilal = sql(schema, "SELECT user_id FROM users WHERE email = 'bilal.demo@example.com'")[0][0]
    await post_job(db_client, real, visibility="DIRECT", target_worker_id=bilal)
    before = sql(schema, "SELECT count(*) FROM users")
    with pytest.raises(demo.InUse):
        await demo.remove(db)
    assert sql(schema, "SELECT count(*) FROM users") == before
