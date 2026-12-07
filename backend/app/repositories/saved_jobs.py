"""Saved jobs: SQL only (NFR-MNT-1). The list itself is `jobs.list_saved`, which shares the
job query every other job read uses."""

from app.core.db import Conn


async def save(conn: Conn, worker_id: int, job_id: int) -> None:
    """Idempotent (REQ-SAVE-2): saving twice keeps the first `saved_at`."""
    await conn.execute(
        "INSERT INTO saved_jobs (worker_id, job_id) VALUES (%s, %s) "
        "ON CONFLICT (worker_id, job_id) DO NOTHING",
        (worker_id, job_id),
    )


async def unsave(conn: Conn, worker_id: int, job_id: int) -> None:
    await conn.execute(
        "DELETE FROM saved_jobs WHERE worker_id = %s AND job_id = %s", (worker_id, job_id)
    )
