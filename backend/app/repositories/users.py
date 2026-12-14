"""Users and worker profiles: SQL only (NFR-MNT-1, NFR-SEC-4)."""

from psycopg import errors

from app.core.db import Conn
from app.core.errors import Conflict

_USER_COLUMNS = """
    u.user_id, u.full_name, u.email, u.phone, u.registered_as, u.created_at,
    u.city_id, c.name AS city_name,
    EXISTS (SELECT 1 FROM worker_profiles wp WHERE wp.user_id = u.user_id) AS is_worker
"""


async def insert_user(
    conn: Conn,
    *,
    full_name: str,
    email: str,
    phone: str,
    password_hash: str,
    registered_as: str,
    city_id: int,
) -> int:
    try:
        cur = await conn.execute(
            """
            INSERT INTO users (full_name, email, phone, password_hash, registered_as, city_id)
            VALUES (%(full_name)s, %(email)s, %(phone)s, %(password_hash)s, %(registered_as)s,
                    %(city_id)s)
            RETURNING user_id
            """,
            {
                "full_name": full_name,
                "email": email,
                "phone": phone,
                "password_hash": password_hash,
                "registered_as": registered_as,
                "city_id": city_id,
            },
        )
    except errors.UniqueViolation as exc:  # users_email_uq: also wins races (REQ-AUTH-2)
        raise Conflict(
            "EMAIL_TAKEN",
            "An account with this e-mail already exists. Try logging in instead.",
            fields={"email": "This e-mail is already registered"},
        ) from exc
    row = await cur.fetchone()
    if row is None:  # INSERT ... RETURNING always yields a row
        raise RuntimeError("user insert returned no row")
    return row["user_id"]


async def insert_worker_profile(conn: Conn, user_id: int) -> bool:
    """Empty profile: OFFLINE, no skills, rating 0 from 0 reviews (REQ-AUTH-5, column defaults).

    Returns False if the user already has one (safe to call twice, even at the same time).
    """
    cur = await conn.execute(
        "INSERT INTO worker_profiles (user_id) VALUES (%s) "
        "ON CONFLICT (user_id) DO NOTHING RETURNING user_id",
        (user_id,),
    )
    return await cur.fetchone() is not None


async def get_credentials_by_email(conn: Conn, email: str) -> dict | None:
    cur = await conn.execute(
        "SELECT user_id, password_hash FROM users WHERE lower(email) = lower(%s)",
        (email,),
    )
    return await cur.fetchone()


async def get_by_id(conn: Conn, user_id: int) -> dict | None:
    """None for a deleted account as well, so a token issued before the deletion is refused."""
    cur = await conn.execute(
        f"SELECT {_USER_COLUMNS} FROM users u JOIN cities c USING (city_id) "  # noqa: S608
        "WHERE u.user_id = %s AND u.deleted_at IS NULL",
        (user_id,),
    )
    return await cur.fetchone()


async def update_password_hash(conn: Conn, user_id: int, password_hash: str) -> None:
    await conn.execute(
        "UPDATE users SET password_hash = %s WHERE user_id = %s", (password_hash, user_id)
    )


async def get_city(conn: Conn, user_id: int) -> dict | None:
    cur = await conn.execute(
        "SELECT u.city_id, c.name AS city_name FROM users u "
        "JOIN cities c ON c.city_id = u.city_id "
        "WHERE u.user_id = %s AND u.deleted_at IS NULL",
        (user_id,),
    )
    return await cur.fetchone()


async def set_city(conn: Conn, user_id: int, city_id: int) -> None:
    await conn.execute("UPDATE users SET city_id = %s WHERE user_id = %s", (city_id, user_id))


async def hold_active(conn: Conn, user_id: int) -> bool:
    """Keep the account from being deleted while this transaction runs; False if it already
    was. A token outlives its account by up to a day, so writes that start something new ask."""
    cur = await conn.execute(
        "SELECT 1 FROM users WHERE user_id = %s AND deleted_at IS NULL FOR SHARE", (user_id,)
    )
    return await cur.fetchone() is not None


# --- Account deletion (TBD-6) -------------------------------------------------------------------


async def find_active(conn: Conn, email: str) -> dict | None:
    cur = await conn.execute(
        "SELECT user_id, full_name, email FROM users "
        "WHERE lower(email) = lower(%s) AND deleted_at IS NULL",
        (email,),
    )
    return await cur.fetchone()


async def lock_active(conn: Conn, user_id: int) -> bool:
    """Lock the account for deletion. NO KEY UPDATE does not block foreign-key checks."""
    cur = await conn.execute(
        "SELECT 1 FROM users WHERE user_id = %s AND deleted_at IS NULL FOR NO KEY UPDATE",
        (user_id,),
    )
    return await cur.fetchone() is not None


async def anonymise(conn: Conn, user_id: int, password_hash: str) -> None:
    """Remove everything that identifies the person and keep the row (TBD-6)."""
    params = {"id": user_id, "hash": password_hash}
    for statement in (
        """
        UPDATE users
        SET full_name = 'Deleted user', email = 'deleted-' || user_id || '@deleted.invalid',
            phone = NULL, password_hash = %(hash)s, deleted_at = now()
        WHERE user_id = %(id)s
        """,
        "UPDATE worker_profiles SET bio = '', availability = 'OFFLINE' WHERE user_id = %(id)s",
        "UPDATE jobs SET address_detail = NULL WHERE customer_id = %(id)s",
        "DELETE FROM worker_skills WHERE worker_id = %(id)s",  # out of search and the feed
        "DELETE FROM saved_jobs WHERE worker_id = %(id)s",
        "DELETE FROM notifications WHERE user_id = %(id)s",
        "DELETE FROM support_tickets WHERE user_id = %(id)s",
    ):
        await conn.execute(statement, params)
