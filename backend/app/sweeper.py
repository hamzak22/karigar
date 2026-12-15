"""Completes, while the API runs, the bookings whose customer never answered (REQ-LIFE-4).

It looks once at startup and then every few minutes. A free-tier API sleeps when nobody uses it;
the look at startup catches up. Several API processes may run it at once (rows are skipped while
another one holds them).
"""

import asyncio
import logging

from app.core.db import Database
from app.services import bookings

log = logging.getLogger("karigar.sweeper")

EVERY_S = 300


async def run(db: Database, every_s: float = EVERY_S) -> None:
    """Runs until cancelled. A failed look (the database is waking up, say) is logged and the
    next one tries again."""
    while True:
        try:
            done = await bookings.complete_overdue(db)
            if done:
                log.info("completed %d booking(s) not confirmed in time", done)
        except Exception:
            log.exception("could not complete overdue bookings")
        await asyncio.sleep(every_s)
