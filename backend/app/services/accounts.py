"""Deleting an account on request (TBD-6). Run by the team with scripts/delete_account.py;
there is no endpoint for it.

The person is removed, not the history: the account becomes "Deleted user", and its finished
bookings and the reviews it gave or received stay, so other people's records and ratings do
not change.
"""

import secrets
from dataclasses import dataclass

from app.core.db import Conn, Database
from app.core.errors import Conflict, NotFound
from app.core.security import hash_password_async
from app.repositories import bids as bids_repo
from app.repositories import bookings as bookings_repo
from app.repositories import jobs as jobs_repo
from app.repositories import notifications as notify
from app.repositories import users as users_repo
from app.repositories import workers as workers_repo
from app.services import notification_templates as tpl

LEFT_NOTE = "The worker has left Karigar."


@dataclass
class Deletion:
    """What deleting an account did."""

    user_id: int
    full_name: str
    jobs_cancelled: int = 0
    requests_declined: int = 0
    bids_withdrawn: int = 0


async def delete_account(db: Database, email: str, *, dry_run: bool = False) -> Deletion:
    """Close what the account leaves open, then anonymise it, in one transaction.

    An active booking on either side stops it (409 ACTIVE_BOOKINGS): the other person is
    counting on that job, so it must be finished or cancelled first. With `dry_run` everything
    runs and is then rolled back, so the result says exactly what would happen.
    """
    # Nobody ever knows this password, and hashing it first keeps Argon2 out of the transaction.
    unusable_hash = await hash_password_async(secrets.token_urlsafe(32))
    async with db.connection() as conn, conn.transaction(force_rollback=dry_run):
        user = await users_repo.find_active(conn, email)
        if user is None:
            raise NotFound("ACCOUNT_NOT_FOUND", "There is no account with this e-mail.")
        done = Deletion(user["user_id"], user["full_name"])
        # The profile first, as for a city change: it waits for a bid or a direct request that
        # is being placed. Then the account, which waits for a job being posted.
        await workers_repo.lock_profile(conn, done.user_id)
        if not await users_repo.lock_active(conn, done.user_id):
            raise NotFound("ACCOUNT_NOT_FOUND", "There is no account with this e-mail.")
        await _close_open_jobs(conn, done)
        await users_repo.anonymise(conn, done.user_id, unusable_hash)
    return done


async def _close_open_jobs(conn: Conn, done: Deletion) -> None:
    me = done.user_id
    # Lock before looking for bookings: an accept in progress is then either seen or prevented.
    jobs = await jobs_repo.lock_open_with(conn, me)
    active = await bookings_repo.count_active(conn, me)
    if active:
        raise Conflict(
            "ACTIVE_BOOKINGS",
            f"This account has {active} booking(s) that are scheduled or in progress. "
            "They must be completed or cancelled first.",
        )
    for job in jobs:
        job_id, title = job["job_id"], job["title"]
        if job["customer_id"] == me:
            await jobs_repo.set_cancelled(conn, job_id, None)
            told = set(await jobs_repo.reject_pending_bids(conn, job_id))
            if job["target_worker_id"] is not None:
                told.add(job["target_worker_id"])
            message = tpl.job_cancelled(title)
            await notify.add_many(conn, sorted(told), tpl.JOB_CANCELLED, message, "JOB", job_id)
            done.jobs_cancelled += 1
            continue
        if job["target_worker_id"] == me:
            await jobs_repo.set_cancelled(conn, job_id, LEFT_NOTE)
            await jobs_repo.reject_pending_bids(conn, job_id)
            type_, message = tpl.DIRECT_DECLINED, tpl.direct_declined_left(title)
            done.requests_declined += 1
        elif await bids_repo.withdraw_pending(conn, job_id, me):
            type_, message = tpl.BID_WITHDRAWN, tpl.bid_withdrawn_left(title)
            done.bids_withdrawn += 1
        else:  # nothing of theirs is left on this job
            continue
        await notify.add(conn, job["customer_id"], type_, message, "JOB", job_id)
