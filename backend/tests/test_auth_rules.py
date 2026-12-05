"""F1 rules that need no database: field validation, throttling, the worker guard."""

import pytest
from fastapi import Depends
from pydantic import ValidationError

from app.core.deps import current_user, require_worker
from app.core.throttle import LoginThrottle
from app.schemas.auth import RegisterIn

VALID = {
    "full_name": "  Ali Raza  ",
    "email": "Ali.Raza@Example.COM",
    "phone": "03001234567",
    "password": "karigar123",
    "city_id": 1,
    "role": "WORKER",
}


def _reg(**overrides):  # type: ignore[no-untyped-def]
    return RegisterIn(**{**VALID, **overrides})


def _errors(**overrides) -> dict[str, str]:  # type: ignore[no-untyped-def]
    with pytest.raises(ValidationError) as info:
        _reg(**overrides)
    return {str(e["loc"][0]): e["msg"] for e in info.value.errors()}


# --- REQ-AUTH-1: the registration form fields ------------------------------------------------


def test_req_auth_1_valid_registration_is_normalised():
    data = _reg()
    assert data.full_name == "Ali Raza"
    assert data.email == "ali.raza@example.com"
    assert data.phone == "+923001234567"
    assert data.role == "WORKER"


@pytest.mark.parametrize("missing", ["full_name", "email", "phone", "password", "city_id", "role"])
def test_req_auth_1_every_field_is_required(missing):  # type: ignore[no-untyped-def]
    payload = {k: v for k, v in VALID.items() if k != missing}
    with pytest.raises(ValidationError) as info:
        RegisterIn(**payload)
    assert info.value.errors()[0]["loc"] == (missing,)


def test_br_1_role_must_be_customer_or_worker():
    assert "role" in _errors(role="ADMIN")


def test_invalid_email_and_city_are_rejected():
    assert "email" in _errors(email="not-an-email")
    assert "city_id" in _errors(city_id=0)


# --- REQ-AUTH-3: Pakistani mobile formats ----------------------------------------------------


@pytest.mark.parametrize(
    ("given", "stored"),
    [
        ("03001234567", "+923001234567"),
        ("+923451234567", "+923451234567"),
        (" 03121234567 ", "+923121234567"),
    ],
)
def test_req_auth_3_accepted_phone_forms(given, stored):  # type: ignore[no-untyped-def]
    assert _reg(phone=given).phone == stored


@pytest.mark.parametrize(
    "bad",
    [
        "0300123456",
        "030012345678",
        "+92300123456",
        "923001234567",
        "04001234567",
        "0300-1234567",
        "+924001234567",
        "phone",
    ],
)
def test_req_auth_3_other_phone_forms_are_rejected(bad):  # type: ignore[no-untyped-def]
    assert "03001234567" in _errors(phone=bad)["phone"]


# --- REQ-AUTH-4: password policy ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("bad", "hint"),
    [
        ("short1", "at least 8"),
        ("onlyletters", "letter and one number"),
        ("12345678", "letter and one number"),
    ],
)
def test_req_auth_4_password_policy(bad, hint):  # type: ignore[no-untyped-def]
    assert hint in _errors(password=bad)["password"]


def test_req_auth_4_very_long_password_is_rejected():
    assert "password" in _errors(password="a1" * 65)


# --- REQ-AUTH-12 / BR-15: throttling ---------------------------------------------------------


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_req_auth_12_five_failures_block_for_sixty_seconds():
    clock = Clock()
    t = LoginThrottle(clock=clock)
    for _ in range(4):
        t.record_failure("a@x.pk")
        assert t.retry_after("a@x.pk") == 0
    t.record_failure("A@X.pk")  # same e-mail, any case
    assert t.retry_after("a@x.pk") == 60
    clock.now += 59.5
    assert t.retry_after("a@x.pk") == 1
    clock.now += 0.5
    assert t.retry_after("a@x.pk") == 0


def test_br_15_throttle_is_a_delay_not_a_lock():
    clock = Clock()
    t = LoginThrottle(clock=clock)
    for _ in range(5):
        t.record_failure("a@x.pk")
    clock.now += 61
    t.record_failure("a@x.pk")  # counting starts again from zero after the cool-down
    assert t.retry_after("a@x.pk") == 0


def test_failures_outside_the_window_do_not_count():
    clock = Clock()
    t = LoginThrottle(clock=clock)
    for _ in range(4):
        t.record_failure("a@x.pk")
    clock.now += 601
    t.record_failure("a@x.pk")
    assert t.retry_after("a@x.pk") == 0


def test_success_clears_the_counter_and_emails_are_independent():
    t = LoginThrottle(clock=Clock())
    for _ in range(4):
        t.record_failure("a@x.pk")
    t.record_success("a@x.pk")
    t.record_failure("a@x.pk")
    assert t.retry_after("a@x.pk") == 0
    for _ in range(5):
        t.record_failure("b@x.pk")
    assert t.retry_after("b@x.pk") == 60
    assert t.retry_after("a@x.pk") == 0


def test_throttle_memory_is_bounded():
    t = LoginThrottle(clock=Clock(), max_keys=100)
    for i in range(1000):
        t.record_failure(f"user{i}@x.pk")
    assert len(t._entries) <= 100


# --- API surface (no database touched) -----------------------------------------------------


async def test_req_ui_9_email_error_is_plain_language(client):
    res = await client.post("/api/auth/register", json={**VALID, "email": "nope"})
    assert res.json()["fields"]["email"] == "Enter a valid e-mail address, like name@example.com"


async def test_req_ui_5_register_validation_errors_are_per_field(client):
    res = await client.post("/api/auth/register", json={**VALID, "phone": "123", "password": "x"})
    assert res.status_code == 422
    body = res.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert set(body["fields"]) == {"phone", "password"}
    assert not body["fields"]["phone"].startswith("Value error")
    assert "x" not in body["fields"].values()  # rejected input is never echoed


async def test_req_auth_9_worker_side_needs_worker_mode(
    app, client, customer_headers, worker_headers
):
    async def worker_only(_=Depends(require_worker)) -> dict:  # type: ignore[no-untyped-def]
        return {"ok": True}

    app.add_api_route("/api/_test/worker", worker_only)

    assert (await client.get("/api/_test/worker", headers=worker_headers)).status_code == 200
    res = await client.get("/api/_test/worker", headers=customer_headers)
    assert res.status_code == 403
    assert res.json()["code"] == "NOT_A_WORKER"
    assert (await client.get("/api/_test/worker")).status_code == 401


async def test_br_1_revised_workers_can_use_the_customer_side(
    app, client, customer_headers, worker_headers
):
    async def customer_side(_=Depends(current_user)) -> dict:  # type: ignore[no-untyped-def]
        return {"ok": True}

    app.add_api_route("/api/_test/customer", customer_side)

    for headers in (customer_headers, worker_headers):
        assert (await client.get("/api/_test/customer", headers=headers)).status_code == 200
    assert (await client.get("/api/_test/customer")).status_code == 401
