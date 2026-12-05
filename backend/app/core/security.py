"""Password hashing (Argon2id) and JWT access tokens.

- NFR-SEC-1: Argon2id, parameters from settings (TBD-2). Hashing is CPU-bound, so the
  async helpers run it in a worker thread to keep the event loop responsive.
- REQ-AUTH-6 / NFR-SEC-2: HS256 JWT carrying `sub` (user id) and `wrk` (has worker mode),
  24 h lifetime. Every account can act as a customer; `wrk` gates the worker side
  (BR-1 revised: one account, both sides, switched by a client-side toggle).
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
from anyio import to_thread
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import Settings, get_settings


@lru_cache
def _hasher() -> PasswordHasher:
    s = get_settings()
    return PasswordHasher(
        time_cost=s.argon2_time_cost,
        memory_cost=s.argon2_memory_kib,
        parallelism=s.argon2_parallelism,
    )


@lru_cache
def _dummy_hash() -> str:
    return _hasher().hash("karigar-dummy-password-for-timing")


def hash_password(password: str) -> str:
    return _hasher().hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher().verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher().check_needs_rehash(password_hash)


def burn_verify_time(password: str) -> None:
    """Spend the same time as a real check when the e-mail is unknown (REQ-AUTH-7)."""
    verify_password(_dummy_hash(), password)


async def hash_password_async(password: str) -> str:
    return await to_thread.run_sync(hash_password, password)


async def verify_password_async(password_hash: str | None, password: str) -> bool:
    if password_hash is None:
        await to_thread.run_sync(burn_verify_time, password)
        return False
    return await to_thread.run_sync(verify_password, password_hash, password)


class InvalidToken(Exception):
    """The token is missing, malformed, tampered with or expired."""


@dataclass(frozen=True, slots=True)
class TokenClaims:
    user_id: int
    is_worker: bool
    expires_at: datetime


def issue_access_token(
    user_id: int, is_worker: bool, settings: Settings | None = None
) -> tuple[str, datetime]:
    """Return a signed token and its expiry time (UTC)."""
    s = settings or get_settings()
    now = datetime.now(UTC).replace(microsecond=0)
    expires_at = now + timedelta(hours=s.jwt_ttl_hours)
    payload = {"sub": str(user_id), "wrk": is_worker, "iat": now, "exp": expires_at}
    token = jwt.encode(payload, s.jwt_secret.get_secret_value(), algorithm=s.jwt_algorithm)
    return token, expires_at


def create_access_token(user_id: int, is_worker: bool, settings: Settings | None = None) -> str:
    return issue_access_token(user_id, is_worker, settings)[0]


def decode_access_token(token: str, settings: Settings | None = None) -> TokenClaims:
    s = settings or get_settings()
    try:
        data = jwt.decode(
            token,
            s.jwt_secret.get_secret_value(),
            algorithms=[s.jwt_algorithm],
            options={"require": ["sub", "wrk", "exp", "iat"]},
        )
        is_worker = data["wrk"]
        if not isinstance(is_worker, bool):
            raise InvalidToken("bad worker flag")
        return TokenClaims(
            user_id=int(data["sub"]),
            is_worker=is_worker,
            expires_at=datetime.fromtimestamp(data["exp"], UTC),
        )
    except (jwt.PyJWTError, KeyError, ValueError, TypeError) as exc:
        raise InvalidToken(str(exc)) from exc
