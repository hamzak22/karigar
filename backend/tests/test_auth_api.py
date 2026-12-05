"""F1 end to end on a real PostgreSQL: register, log in, /auth/me (REQ-AUTH-1 to 12)."""

import asyncio

import psycopg
import pytest
from argon2 import PasswordHasher

from app.core.security import decode_access_token, issue_access_token

pytestmark = pytest.mark.db

CUSTOMER = {
    "full_name": "Sana Malik",
    "email": "Sana@Example.com",
    "phone": "03001234567",
    "password": "karigar123",
    "city_id": 1,
    "role": "CUSTOMER",
}
WORKER = {
    **CUSTOMER,
    "full_name": "Ali Raza",
    "email": "ali@example.com",
    "role": "WORKER",
    "phone": "+923451234567",
}


async def _register(client, payload):  # type: ignore[no-untyped-def]
    return await client.post("/api/auth/register", json=payload)


async def _login(client, email, password):  # type: ignore[no-untyped-def]
    return await client.post("/api/auth/login", json={"email": email, "password": password})


def _row(url: str, sql: str, *params):  # type: ignore[no-untyped-def]
    with psycopg.connect(url) as conn:
        return conn.execute(sql, params).fetchone()


# --- Registration ------------------------------------------------------------------------------


async def test_req_auth_1_customer_registers_and_is_signed_in(db_client):
    res = await _register(db_client, CUSTOMER)
    assert res.status_code == 201
    body = res.json()
    user = body["user"]
    assert user["full_name"] == "Sana Malik"
    assert user["email"] == "sana@example.com"
    assert user["phone"] == "+923001234567"
    assert user["registered_as"] == "CUSTOMER"
    assert user["is_worker"] is False
    assert user["city"] == {"city_id": 1, "name": "Islamabad"}
    assert body["token_type"] == "bearer"
    claims = decode_access_token(body["access_token"])
    assert (claims.user_id, claims.is_worker) == (user["user_id"], False)


async def test_req_auth_4_password_never_returned_and_stored_as_argon2id(db_client, schema):
    res = await _register(db_client, CUSTOMER)
    assert "password" not in res.text and "karigar123" not in res.text
    (stored,) = _row(schema, "SELECT password_hash FROM users WHERE email = %s", "sana@example.com")
    assert stored.startswith("$argon2id$")


async def test_req_auth_5_worker_gets_empty_profile(db_client, schema):
    res = await _register(db_client, WORKER)
    assert res.status_code == 201
    uid = res.json()["user"]["user_id"]
    profile = _row(
        schema,
        "SELECT availability, avg_rating, rating_count, bio, experience_years "
        "FROM worker_profiles WHERE user_id = %s",
        uid,
    )
    assert profile == ("OFFLINE", 0, 0, "", 0)
    (skills,) = _row(schema, "SELECT count(*) FROM worker_skills WHERE worker_id = %s", uid)
    assert skills == 0


async def test_req_auth_5_customer_gets_no_worker_profile(db_client, schema):
    uid = (await _register(db_client, CUSTOMER)).json()["user"]["user_id"]
    assert _row(schema, "SELECT 1 FROM worker_profiles WHERE user_id = %s", uid) is None


async def test_req_auth_2_duplicate_email_any_case_gives_409(db_client):
    assert (await _register(db_client, CUSTOMER)).status_code == 201
    res = await _register(db_client, {**WORKER, "email": "SANA@example.COM"})
    assert res.status_code == 409
    body = res.json()
    assert body["code"] == "EMAIL_TAKEN"
    assert "email" in body["fields"]


async def test_req_auth_2_simultaneous_registrations_create_one_account(db_client, schema):
    results = await asyncio.gather(*[_register(db_client, CUSTOMER) for _ in range(5)])
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409, 409]
    (count,) = _row(schema, "SELECT count(*) FROM users")
    assert count == 1


async def test_unknown_city_is_a_field_error(db_client, schema):
    res = await _register(db_client, {**CUSTOMER, "city_id": 9999})
    assert res.status_code == 422
    assert res.json()["code"] == "UNKNOWN_CITY"
    assert "city_id" in res.json()["fields"]
    (count,) = _row(schema, "SELECT count(*) FROM users")
    assert count == 0  # nothing half-written


# --- Login -------------------------------------------------------------------------------------


async def test_req_auth_6_login_returns_24h_token_with_worker_flag(db_client):
    await _register(db_client, WORKER)
    res = await _login(db_client, "ALI@example.com", "karigar123")
    assert res.status_code == 200
    body = res.json()
    claims = decode_access_token(body["access_token"])
    assert claims.is_worker is True and claims.user_id == body["user"]["user_id"]
    hours = (claims.expires_at - claims.expires_at.now(claims.expires_at.tzinfo)).total_seconds()
    assert 23.9 * 3600 < hours <= 24 * 3600


async def test_req_auth_7_wrong_password_and_unknown_email_look_identical(db_client):
    await _register(db_client, CUSTOMER)
    wrong_pw = await _login(db_client, "sana@example.com", "wrongpass1")
    no_user = await _login(db_client, "nobody@example.com", "karigar123")
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json()
    assert wrong_pw.json()["code"] == "INVALID_CREDENTIALS"


async def test_req_auth_12_br_15_sixth_attempt_throttled_then_recovers(db_app, db_client):
    await _register(db_client, CUSTOMER)
    clock = [1000.0]
    db_app.state.login_throttle.clock = lambda: clock[0]

    for _ in range(5):
        assert (await _login(db_client, "sana@example.com", "wrongpass1")).status_code == 401
    blocked = await _login(db_client, "sana@example.com", "karigar123")  # even the right one
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "LOGIN_THROTTLED"
    assert blocked.headers["Retry-After"] == "60"

    other = await _register(db_client, WORKER)  # other e-mails are unaffected
    assert other.status_code == 201
    assert (await _login(db_client, "ali@example.com", "karigar123")).status_code == 200

    clock[0] += 60
    ok = await _login(db_client, "sana@example.com", "karigar123")  # no account lock (BR-15)
    assert ok.status_code == 200


async def test_tbd_2_login_upgrades_hash_when_argon2_settings_change(db_client, schema):
    await _register(db_client, CUSTOMER)
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash("karigar123")
    with psycopg.connect(schema, autocommit=True) as conn:
        conn.execute("UPDATE users SET password_hash = %s", (weak,))
    assert (await _login(db_client, "sana@example.com", "karigar123")).status_code == 200
    (stored,) = _row(schema, "SELECT password_hash FROM users")
    assert stored != weak and stored.startswith("$argon2id$")


# --- Current user ----------------------------------------------------------------------------


async def test_auth_me_returns_own_account(db_client):
    token = (await _register(db_client, WORKER)).json()["access_token"]
    res = await db_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["email"] == "ali@example.com"
    assert res.json()["registered_as"] == "WORKER"
    assert res.json()["is_worker"] is True
    assert "password_hash" not in res.json()


async def test_req_auth_8_auth_me_requires_valid_token(db_client):
    assert (await db_client.get("/api/auth/me")).status_code == 401
    token, _ = issue_access_token(424242, False)  # validly signed, account does not exist
    res = await db_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401
    assert res.json()["code"] == "SESSION_EXPIRED"


async def test_req_auth_8_register_and_login_need_no_token(db_client):
    assert (await _register(db_client, CUSTOMER)).status_code == 201
    assert (await _login(db_client, "sana@example.com", "karigar123")).status_code == 200


# --- Worker mode (BR-1 revised: one account, both sides) --------------------------------------


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_br_1_customer_turns_on_worker_mode(db_client, schema):
    reg = (await _register(db_client, CUSTOMER)).json()
    uid = reg["user"]["user_id"]

    res = await db_client.post("/api/workers/me", headers=_bearer(reg["access_token"]))
    assert res.status_code == 200
    body = res.json()
    assert body["user"]["is_worker"] is True
    assert body["user"]["registered_as"] == "CUSTOMER"  # the sign-up choice is kept
    assert decode_access_token(body["access_token"]).is_worker is True
    profile = _row(
        schema, "SELECT availability, rating_count FROM worker_profiles WHERE user_id = %s", uid
    )
    assert profile == ("OFFLINE", 0)

    me = await db_client.get("/api/auth/me", headers=_bearer(body["access_token"]))
    assert me.json()["is_worker"] is True
    login = await _login(db_client, "sana@example.com", "karigar123")
    assert decode_access_token(login.json()["access_token"]).is_worker is True


async def test_br_1_worker_mode_is_idempotent_and_refreshes_old_tokens(db_client, schema):
    reg = (await _register(db_client, CUSTOMER)).json()
    old_token = reg["access_token"]  # says "not a worker"
    calls = [db_client.post("/api/workers/me", headers=_bearer(old_token)) for _ in range(3)]
    results = await asyncio.gather(*calls)
    assert [r.status_code for r in results] == [200, 200, 200]
    assert all(decode_access_token(r.json()["access_token"]).is_worker for r in results)
    (count,) = _row(schema, "SELECT count(*) FROM worker_profiles")
    assert count == 1


async def test_registered_worker_calling_worker_mode_keeps_profile(db_client, schema):
    reg = (await _register(db_client, WORKER)).json()
    uid = reg["user"]["user_id"]
    with psycopg.connect(schema, autocommit=True) as conn:
        conn.execute(
            "UPDATE worker_profiles SET bio = 'Ten years of wiring' WHERE user_id = %s", (uid,)
        )
    res = await db_client.post("/api/workers/me", headers=_bearer(reg["access_token"]))
    assert res.status_code == 200
    (bio,) = _row(schema, "SELECT bio FROM worker_profiles WHERE user_id = %s", uid)
    assert bio == "Ten years of wiring"  # nothing reset


async def test_worker_mode_needs_a_live_account(db_client):
    assert (await db_client.post("/api/workers/me")).status_code == 401
    token, _ = issue_access_token(424242, False)
    res = await db_client.post("/api/workers/me", headers=_bearer(token))
    assert res.status_code == 401
    assert res.json()["code"] == "SESSION_EXPIRED"
