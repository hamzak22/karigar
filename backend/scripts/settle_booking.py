"""Settle a booking whose two sides disagree about whether the work is done.

    python scripts/settle_booking.py 12 complete            # shows what would happen
    python scripts/settle_booking.py 12 complete --confirm  # the work counts as done
    python scripts/settle_booking.py 12 reopen --confirm    # back to in progress

It uses DATABASE_URL (a .env file in backend/ is honoured). `complete` takes a booking in progress
or waiting for confirmation. `reopen` takes one waiting for confirmation, or completed without a
review; afterwards either side can cancel it as usual. Both sides get a notification.
"""

import argparse
import asyncio
import sys
from pathlib import Path

from psycopg.conninfo import conninfo_to_dict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.core.db import Database  # noqa: E402
from app.core.errors import AppError  # noqa: E402
from app.services.bookings import settle  # noqa: E402


async def run(booking_id: int, outcome: str, confirm: bool) -> None:
    settings = get_settings()
    target = conninfo_to_dict(settings.database_url.get_secret_value())
    print(f"database: {target.get('dbname')} on {target.get('host')}")
    db = Database(settings)
    await db.open()
    try:
        status = "COMPLETED" if outcome == "complete" else "IN_PROGRESS"
        old, title = await settle(db, booking_id, status, dry_run=not confirm)
    except AppError as exc:
        sys.exit(f"Nothing was changed. {exc.message}")
    finally:
        await db.close()
    print(f"booking {booking_id} ({title}): {old} -> {status}")
    if not confirm:
        print("Nothing was changed. Run again with --confirm to do it.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("booking_id", type=int)
    parser.add_argument("outcome", choices=["complete", "reopen"])
    parser.add_argument("--confirm", action="store_true", help="do it, not just check")
    args = parser.parse_args()
    # psycopg's async driver cannot use Windows' default Proactor loop.
    factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    asyncio.run(run(args.booking_id, args.outcome, args.confirm), loop_factory=factory)


if __name__ == "__main__":
    main()
