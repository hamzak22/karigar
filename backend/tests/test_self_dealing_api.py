"""BR-1 revised, API side: if a self-dealing write reaches the database, the user gets a 422
explaining why (not a 500). Later features check first with their own messages (F4, F5, F8)."""

import pytest
from fastapi import Depends

from app.core.db import Database
from app.core.deps import get_db

pytestmark = pytest.mark.db


async def test_br_1_self_bid_reaching_the_database_is_a_clear_422(db_app, db_client):
    async def self_bid(db: Database = Depends(get_db)) -> dict:
        async with db.transaction() as conn:
            cur = await conn.execute(
                "INSERT INTO users (full_name, email, phone, password_hash, registered_as, "
                "city_id) VALUES ('Ali', 'a@x.pk', '+923001234567', 'x', 'WORKER', 1) "
                "RETURNING user_id"
            )
            uid = (await cur.fetchone())["user_id"]
            await conn.execute("INSERT INTO worker_profiles (user_id) VALUES (%s)", (uid,))
            cur = await conn.execute(
                "INSERT INTO jobs (customer_id, category_id, city_id, title, description, area,"
                " visibility) VALUES (%s, 1, 1, 'Fix fan', 'Ceiling fan hums', 'G-9', 'PUBLIC')"
                " RETURNING job_id",
                (uid,),
            )
            job = (await cur.fetchone())["job_id"]
            await conn.execute(
                "INSERT INTO bids (job_id, worker_id, amount, fee_type, eta_minutes) "
                "VALUES (%s, %s, 1000, 'FLAT', 60)",
                (job, uid),
            )
        return {}

    db_app.add_api_route("/api/_test/self-bid", self_bid, methods=["POST"])

    res = await db_client.post("/api/_test/self-bid")
    assert res.status_code == 422
    assert res.json() == {"code": "OWN_JOB", "message": "You cannot bid on a job you posted."}


async def test_unexpected_constraint_stays_a_hidden_500(db_app):
    import httpx

    async def other_violation(db: Database = Depends(get_db)) -> dict:
        async with db.transaction() as conn:
            await conn.execute("INSERT INTO worker_skills VALUES (999999, 1, 0)")
        return {}

    db_app.add_api_route("/api/_test/other", other_violation, methods=["POST"])
    transport = httpx.ASGITransport(app=db_app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.post("/api/_test/other")
    assert res.status_code == 500
    assert res.json()["code"] == "INTERNAL_ERROR"
    assert "worker_skills" not in res.text
