"""F2 end to end: own profile, edits, skills, public profile (REQ-PROF-1 to 7)."""

import pytest

from tests.factories import ELECTRICIAN, PLUMBER, register, sql, worker

pytestmark = pytest.mark.db


async def test_req_auth_5_new_worker_profile_defaults(db_client):
    w = await register(db_client, "WORKER")
    res = await db_client.get("/api/workers/me", headers=w.headers)
    assert res.status_code == 200
    body = res.json()
    assert body["worker_id"] == w.user_id
    assert (body["availability"], body["avg_rating"], body["rating_count"]) == ("OFFLINE", 0, 0)
    assert body["skills"] == [] and body["bio"] == "" and body["experience_years"] == 0
    assert body["city"]["name"] == "Islamabad"
    assert "phone" not in body


async def test_req_auth_9_profile_needs_worker_mode(db_client):
    c = await register(db_client)
    for method, url, body in [
        ("GET", "/api/workers/me", None),
        ("PUT", "/api/workers/me", {"bio": "x"}),
        ("PUT", "/api/workers/me/skills", {"skills": []}),
    ]:
        res = await db_client.request(method, url, headers=c.headers, json=body)
        assert res.status_code == 403 and res.json()["code"] == "NOT_A_WORKER"


async def test_req_prof_1_2_partial_update(db_client):
    w = await register(db_client, "WORKER")
    res = await db_client.put(
        "/api/workers/me",
        headers=w.headers,
        json={"bio": "  Ten years of wiring  ", "experience_years": 10},
    )
    assert res.status_code == 200
    res = await db_client.put("/api/workers/me", headers=w.headers, json={"availability": "BUSY"})
    body = res.json()
    assert (body["bio"], body["experience_years"], body["availability"]) == (
        "Ten years of wiring",
        10,
        "BUSY",
    )


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"bio": "x" * 501}, "bio"),
        ({"experience_years": 61}, "experience_years"),
        ({"experience_years": -1}, "experience_years"),
        ({"experience_years": 2.5}, "experience_years"),
        ({"availability": "ON_LEAVE"}, "availability"),
        ({}, "_"),
    ],
)
async def test_req_prof_1_2_invalid_updates(db_client, payload, field):  # type: ignore[no-untyped-def]
    w = await register(db_client, "WORKER")
    res = await db_client.put("/api/workers/me", headers=w.headers, json=payload)
    assert res.status_code == 422
    assert field in res.json()["fields"]


async def test_req_prof_5_rating_is_read_only(db_client, schema):
    w = await register(db_client, "WORKER")
    res = await db_client.put(
        "/api/workers/me",
        headers=w.headers,
        json={"bio": "Hi", "avg_rating": 5, "rating_count": 99},
    )
    assert res.status_code == 422
    assert sql(schema, "SELECT avg_rating, rating_count, bio FROM worker_profiles")[0] == (0, 0, "")


async def test_req_prof_3_4_replace_skills(db_client):
    w = await register(db_client, "WORKER")
    res = await db_client.put(
        "/api/workers/me/skills",
        headers=w.headers,
        json={
            "skills": [
                {"category_id": PLUMBER, "hourly_rate": 800},
                {"category_id": ELECTRICIAN, "hourly_rate": 1200},
            ]
        },
    )
    assert res.status_code == 200
    names = [(s["category"]["name_en"], s["hourly_rate"]) for s in res.json()["skills"]]
    assert names == [("Electrician", 1200), ("Plumber", 800)]
    assert res.json()["skills"][0]["category"]["name_roman_urdu"] == "Bijli Mistri"

    res = await db_client.put(
        "/api/workers/me/skills",
        headers=w.headers,
        json={"skills": [{"category_id": PLUMBER, "hourly_rate": 900}]},
    )
    assert [(s["category"]["category_id"], s["hourly_rate"]) for s in res.json()["skills"]] == [
        (PLUMBER, 900)
    ]
    res = await db_client.put("/api/workers/me/skills", headers=w.headers, json={"skills": []})
    assert res.json()["skills"] == []


@pytest.mark.parametrize(
    "skills",
    [
        [{"category_id": PLUMBER, "hourly_rate": 0}],
        [{"category_id": PLUMBER, "hourly_rate": 100_001}],
        [{"category_id": PLUMBER, "hourly_rate": 500.5}],
        [
            {"category_id": PLUMBER, "hourly_rate": 500},
            {"category_id": PLUMBER, "hourly_rate": 600},
        ],
    ],
    ids=["zero-rate", "rate-too-high", "fractional-rate", "same-trade-twice"],
)
async def test_req_prof_3_4_invalid_skill_lists(db_client, schema, skills):  # type: ignore[no-untyped-def]
    w = await worker(db_client, {ELECTRICIAN: 1000})
    res = await db_client.put("/api/workers/me/skills", headers=w.headers, json={"skills": skills})
    assert res.status_code == 422
    assert sql(schema, "SELECT category_id FROM worker_skills") == [(ELECTRICIAN,)]  # unchanged


async def test_unknown_trade_is_rejected_and_nothing_changes(db_client, schema):
    w = await worker(db_client, {ELECTRICIAN: 1000})
    res = await db_client.put(
        "/api/workers/me/skills",
        headers=w.headers,
        json={
            "skills": [
                {"category_id": PLUMBER, "hourly_rate": 1},
                {"category_id": 999, "hourly_rate": 1},
            ]
        },
    )
    assert res.status_code == 422 and res.json()["code"] == "UNKNOWN_CATEGORY"
    assert sql(schema, "SELECT category_id FROM worker_skills") == [(ELECTRICIAN,)]


async def test_req_prof_6_public_profile_needs_a_skill(db_client):
    viewer = await register(db_client)
    w = await register(db_client, "WORKER")
    res = await db_client.get(f"/api/workers/{w.user_id}", headers=viewer.headers)
    assert res.status_code == 404 and res.json()["code"] == "WORKER_NOT_FOUND"
    own = await db_client.get(f"/api/workers/{w.user_id}", headers=w.headers)
    assert own.status_code == 200  # the owner can preview it

    await db_client.put(
        "/api/workers/me/skills",
        headers=w.headers,
        json={"skills": [{"category_id": PLUMBER, "hourly_rate": 800}]},
    )
    res = await db_client.get(f"/api/workers/{w.user_id}", headers=viewer.headers)
    assert res.status_code == 200
    body = res.json()
    assert body["skills"][0]["hourly_rate"] == 800 and body["recent_reviews"] == []
    assert "phone" not in res.text and "+92" not in res.text  # BR-10


async def test_public_profile_of_a_customer_or_unknown_id_is_404(db_client):
    viewer = await register(db_client)
    other = await register(db_client)
    for wid in (other.user_id, 999999):
        assert (
            await db_client.get(f"/api/workers/{wid}", headers=viewer.headers)
        ).status_code == 404


async def test_br_13_rating_shown_to_one_decimal_with_recent_reviews(db_client, schema):
    w = await worker(db_client)
    c = await register(db_client, name="Sana Malik")
    # F6 to F8 have no API yet: build a completed booking and its review in SQL.
    job = sql(
        schema,
        "INSERT INTO jobs (customer_id, category_id, city_id, title, description, area, "
        "visibility, status) VALUES (%s, 2, 1, 'Fix tap', 'Tap leaks badly', 'G-9', 'PUBLIC', "
        "'COMPLETED') RETURNING job_id",
        c.user_id,
    )[0][0]
    bid = sql(
        schema,
        "INSERT INTO bids (job_id, worker_id, amount, fee_type, eta_minutes, status) "
        "VALUES (%s, %s, 1000, 'FLAT', 60, 'ACCEPTED') RETURNING bid_id",
        job,
        w.user_id,
    )[0][0]
    booking = sql(
        schema,
        "INSERT INTO bookings (job_id, bid_id, customer_id, worker_id, agreed_price, fee_type, "
        "status, started_at, completed_at) VALUES (%s, %s, %s, %s, 1000, 'FLAT', 'COMPLETED', "
        "now(), now()) RETURNING booking_id",
        job,
        bid,
        c.user_id,
        w.user_id,
    )[0][0]
    sql(
        schema,
        "INSERT INTO reviews (booking_id, customer_id, worker_id, rating, comment) "
        "VALUES (%s, %s, %s, 4, 'Quick and tidy')",
        booking,
        c.user_id,
        w.user_id,
    )
    sql(
        schema,
        "UPDATE worker_profiles SET avg_rating = 4.25, rating_count = 4 WHERE user_id = %s",
        w.user_id,
    )

    body = (await db_client.get(f"/api/workers/{w.user_id}", headers=c.headers)).json()
    assert body["avg_rating"] == 4.3 and body["rating_count"] == 4
    review = body["recent_reviews"][0]
    assert (review["rating"], review["comment"], review["customer_name"]) == (
        4,
        "Quick and tidy",
        "Sana",
    )
