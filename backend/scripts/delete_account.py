"""Delete an account at its owner's request, by anonymising it (TBD-6).

    python scripts/delete_account.py someone@example.com            # shows what would happen
    python scripts/delete_account.py someone@example.com --confirm  # does it; cannot be undone

It uses DATABASE_URL (a .env file in backend/ is honoured). First make sure the request really
comes from the owner, for example by asking them to send it from Help & support while signed in.

Removed: name, e-mail, phone, password, bio, trades, street addresses, saved jobs, notifications
and support requests. Kept: finished bookings, bids, reviews and job descriptions. Free text the
person typed (a job description, a note) is not searched for personal details.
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
from app.services.accounts import delete_account  # noqa: E402


async def run(email: str, confirm: bool) -> None:
    settings = get_settings()
    target = conninfo_to_dict(settings.database_url.get_secret_value())
    print(f"database: {target.get('dbname')} on {target.get('host')}")
    db = Database(settings)
    await db.open()
    try:
        done = await delete_account(db, email, dry_run=not confirm)
    except AppError as exc:
        sys.exit(f"Nothing was changed. {exc.message}")
    finally:
        await db.close()
    print(
        f"account {done.user_id} ({done.full_name}): {'deleted' if confirm else 'can be deleted'}"
    )
    print(f"  open jobs cancelled:      {done.jobs_cancelled}")
    print(f"  direct requests declined: {done.requests_declined}")
    print(f"  bids withdrawn:           {done.bids_withdrawn}")
    if not confirm:
        print("Nothing was changed. Run again with --confirm to delete it; this cannot be undone.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("email")
    parser.add_argument("--confirm", action="store_true", help="delete it, not just check")
    args = parser.parse_args()
    # psycopg's async driver cannot use Windows' default Proactor loop.
    factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    asyncio.run(run(args.email, args.confirm), loop_factory=factory)


if __name__ == "__main__":
    main()
