"""F1 authentication: register, log in, current user, turn on worker mode.

Business rules: REQ-AUTH-1 to 12, BR-15, and BR-1 as revised: one account can act on both
sides. Everyone can act as a customer; worker mode is on once the account has a worker
profile, created at sign-up (role WORKER) or later by `enable_worker_mode`.
No HTTP here: errors are domain errors from `core.errors` (NFR-MNT-1).
"""

from app.core.config import Settings
from app.core.db import Database
from app.core.errors import RuleViolation, TooManyRequests, Unauthenticated
from app.core.security import (
    hash_password_async,
    issue_access_token,
    needs_rehash,
    verify_password_async,
)
from app.core.throttle import LoginThrottle
from app.repositories import catalog as catalog_repo
from app.repositories import users as users_repo
from app.repositories import workers as workers_repo
from app.schemas.auth import AccountUpdateIn, AuthOut, CityOut, LoginIn, RegisterIn, UserOut
from app.services import workers as workers_service


def _invalid_credentials() -> Unauthenticated:
    """One generic answer for unknown e-mail and wrong password alike (REQ-AUTH-7)."""
    return Unauthenticated(
        "INVALID_CREDENTIALS", "The e-mail or password is not correct. Please try again."
    )


def _session_expired() -> Unauthenticated:
    return Unauthenticated("SESSION_EXPIRED", "Your session has ended. Please log in again.")


def _user_out(row: dict) -> UserOut:
    return UserOut(
        user_id=row["user_id"],
        full_name=row["full_name"],
        email=row["email"],
        phone=row["phone"],
        registered_as=row["registered_as"],
        is_worker=row["is_worker"],
        city=CityOut(city_id=row["city_id"], name=row["city_name"]),
        created_at=row["created_at"],
    )


def _auth_out(user: UserOut, settings: Settings) -> AuthOut:
    token, expires_at = issue_access_token(user.user_id, user.is_worker, settings)
    return AuthOut(access_token=token, expires_at=expires_at, user=user)


async def register(db: Database, settings: Settings, data: RegisterIn) -> AuthOut:
    """Create the account (and, for Workers, the empty worker profile) in one transaction.

    Returns a token as well, so a new user lands on their home screen without a second login.
    """
    # Hash before taking a connection: Argon2 is slow on purpose and must not hold the pool.
    password_hash = await hash_password_async(data.password)

    async with db.transaction() as conn:
        if not await catalog_repo.city_exists(conn, data.city_id):
            raise RuleViolation(
                "UNKNOWN_CITY",
                "Please choose a city from the list.",
                fields={"city_id": "Please choose a city from the list"},
            )
        user_id = await users_repo.insert_user(
            conn,
            full_name=data.full_name,
            email=data.email,
            phone=data.phone,
            password_hash=password_hash,
            registered_as=data.role,
            city_id=data.city_id,
        )
        if data.role == "WORKER":
            await users_repo.insert_worker_profile(conn, user_id)  # REQ-AUTH-5
        row = await users_repo.get_by_id(conn, user_id)

    if row is None:  # just written or just verified in this request
        raise RuntimeError("user row vanished during the request")
    return _auth_out(_user_out(row), settings)


async def login(
    db: Database, settings: Settings, throttle: LoginThrottle, data: LoginIn
) -> AuthOut:
    wait = throttle.retry_after(data.email)
    if wait:
        raise TooManyRequests(
            "LOGIN_THROTTLED",
            f"Too many attempts. Please wait {wait} seconds and try again.",
            headers={"Retry-After": str(wait)},
        )

    async with db.connection() as conn:
        creds = await users_repo.get_credentials_by_email(conn, data.email)

    # Same work and the same answer whether the e-mail exists or not (REQ-AUTH-7).
    stored_hash = creds["password_hash"] if creds else None
    if not await verify_password_async(stored_hash, data.password) or creds is None:
        throttle.record_failure(data.email)
        raise _invalid_credentials()

    throttle.record_success(data.email)
    # Argon2 settings were raised since this hash was made (TBD-2): upgrade it now.
    new_hash = None
    if needs_rehash(creds["password_hash"]):
        new_hash = await hash_password_async(data.password)
    async with db.transaction() as conn:
        if new_hash is not None:
            await users_repo.update_password_hash(conn, creds["user_id"], new_hash)
        row = await users_repo.get_by_id(conn, creds["user_id"])

    if row is None:  # just written or just verified in this request
        raise RuntimeError("user row vanished during the request")
    return _auth_out(_user_out(row), settings)


async def current_user_profile(db: Database, user_id: int) -> UserOut:
    async with db.connection() as conn:
        row = await users_repo.get_by_id(conn, user_id)
    if row is None:  # account removed after the token was issued
        raise _session_expired()
    return _user_out(row)


async def update_account(db: Database, user_id: int, data: AccountUpdateIn) -> UserOut:
    """Change the account's home city.

    For a customer it is the default city when posting; each job still has its own city. For
    a worker it is also where they work (BR-3, BR-12): the feed, bidding and direct requests
    follow at once, and `workers.leave_city` closes what is left open in the old city.
    """
    async with db.transaction() as conn:
        # Locks the worker profile FOR UPDATE if there is one (False for a customer).
        is_worker = await workers_repo.lock_profile(conn, user_id)
        current = await users_repo.get_city(conn, user_id)
        if current is None:
            raise _session_expired()
        if current["city_id"] != data.city_id:
            if not await catalog_repo.city_exists(conn, data.city_id):
                raise RuleViolation(
                    "UNKNOWN_CITY",
                    "Please choose a city from the list.",
                    fields={"city_id": "Please choose a city from the list"},
                )
            if is_worker:
                await workers_service.leave_city(conn, user_id, data.city_id)
            await users_repo.set_city(conn, user_id, data.city_id)
        row = await users_repo.get_by_id(conn, user_id)

    if row is None:  # verified in this transaction
        raise RuntimeError("user row vanished during the request")
    return _user_out(row)


async def enable_worker_mode(db: Database, settings: Settings, user_id: int) -> AuthOut:
    """Give an account the Worker side (empty profile) and a token that says so.

    Idempotent: an existing worker just gets a fresh token. That also repairs an old token
    from before worker mode was turned on, e.g. on another device.
    """
    async with db.transaction() as conn:
        if await users_repo.get_by_id(conn, user_id) is None:
            raise _session_expired()
        await users_repo.insert_worker_profile(conn, user_id)  # no-op if already a worker
        row = await users_repo.get_by_id(conn, user_id)

    if row is None:  # just verified in this transaction
        raise RuntimeError("user row vanished during the request")
    return _auth_out(_user_out(row), settings)
