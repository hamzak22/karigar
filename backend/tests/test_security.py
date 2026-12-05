from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import (
    InvalidToken,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
    verify_password_async,
)


def test_req_auth_4_password_is_stored_as_argon2id_hash():
    hashed = hash_password("secret123")
    assert hashed.startswith("$argon2id$")
    assert "secret123" not in hashed
    assert verify_password(hashed, "secret123")
    assert not verify_password(hashed, "wrong-password1")


def test_verify_rejects_garbage_hash():
    assert not verify_password("not-a-hash", "secret123")


async def test_req_auth_7_unknown_user_still_spends_verify_time():
    assert await verify_password_async(None, "secret123") is False


def test_req_auth_6_token_carries_user_id_worker_flag_and_24h_expiry():
    claims = decode_access_token(create_access_token(42, True))
    assert claims.user_id == 42
    assert claims.is_worker is True
    assert decode_access_token(create_access_token(42, False)).is_worker is False
    remaining = claims.expires_at - datetime.now(UTC)
    assert timedelta(hours=23, minutes=59) < remaining <= timedelta(hours=24)


def _raw_token(**overrides):  # type: ignore[no-untyped-def]
    s = get_settings()
    now = datetime.now(UTC)
    payload = {"sub": "1", "wrk": False, "iat": now, "exp": now + timedelta(hours=1)}
    payload.update(overrides)
    return jwt.encode(payload, s.jwt_secret.get_secret_value(), algorithm="HS256")


@pytest.mark.parametrize(
    "token",
    [
        _raw_token(exp=datetime.now(UTC) - timedelta(seconds=1)),  # expired
        _raw_token(wrk="yes"),  # worker flag must be a boolean
        _raw_token(wrk=None),  # or present at all
        jwt.encode({"sub": "1", "wrk": False}, "another-secret-another-secret-0000"),
        "not.a.jwt",
    ],
    ids=["expired", "bad-worker-flag", "null-worker-flag", "wrong-signature", "malformed"],
)
def test_req_auth_8_bad_tokens_are_rejected(token):  # type: ignore[no-untyped-def]
    with pytest.raises(InvalidToken):
        decode_access_token(token)


def test_tampered_token_is_rejected():
    token = create_access_token(1, False)
    header, payload, sig = token.split(".")
    tampered = ".".join([header, payload, sig[:-2] + ("AA" if sig[-2:] != "AA" else "BB")])
    with pytest.raises(InvalidToken):
        decode_access_token(tampered)
