"""F11 Saved jobs: a worker's shortlist of jobs to come back to (REQ-SAVE-1 to 5).

- Save: only a job the worker can see in their feed now (open, matching, or a direct request
  to them); never their own job. Saving twice is fine and changes nothing (REQ-SAVE-2).
- Unsave: always succeeds, saved or not.
- List: most recently saved first; jobs that are no longer open stay, flagged with
  `available = false` (REQ-SAVE-4), until the worker removes them.
"""

from app.core.db import Database
from app.core.errors import RuleViolation
from app.repositories import jobs as jobs_repo
from app.repositories import saved_jobs as repo
from app.schemas.common import Page, PageParams
from app.schemas.jobs import SavedJobOut
from app.services.jobs import can_see, job_not_found, not_open, to_out


async def save(db: Database, worker_id: int, job_id: int) -> None:
    async with db.transaction() as conn:
        row = await jobs_repo.get_for_viewer(conn, job_id, worker_id)
        if row is not None and row["saved_at"] is not None:
            return  # already saved: nothing to do, even if it has closed since
        if row is None or not can_see(row, worker_id):
            raise job_not_found()
        if row["customer_id"] == worker_id:
            raise RuleViolation("OWN_JOB", "You cannot save your own job.")
        if row["status"] != "OPEN":
            raise not_open()
        await repo.save(conn, worker_id, job_id)


async def unsave(db: Database, worker_id: int, job_id: int) -> None:
    async with db.transaction() as conn:
        await repo.unsave(conn, worker_id, job_id)


async def list_own(db: Database, worker_id: int, params: PageParams) -> Page[SavedJobOut]:
    async with db.connection() as conn:
        rows = await jobs_repo.list_saved(conn, worker_id, params.size + 1, params.offset)
    return Page[SavedJobOut](
        items=[
            SavedJobOut(
                saved_at=r["saved_at"],
                available=r["status"] == "OPEN" and can_see(r, worker_id),
                job=to_out(r, worker_id),
            )
            for r in rows[: params.size]
        ],
        page=params.page,
        size=params.size,
        has_more=len(rows) > params.size,
    )
