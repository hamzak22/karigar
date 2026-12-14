"""The API on a freshly built test database, for the Playwright and load tests.

    python scripts/e2e_server.py [--port 8001] [--demo]

It WIPES the database in TEST_DATABASE_URL, whose name must end in `_test`, then applies the
migrations and the catalog (and the demo data with --demo) and serves until stopped.
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path

import psycopg
import uvicorn
from psycopg.conninfo import conninfo_to_dict

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import migrate  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--demo", action="store_true", help="add seeds/demo.py")
    args = parser.parse_args()

    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        sys.exit("TEST_DATABASE_URL is not set")
    if not str(conninfo_to_dict(url).get("dbname", "")).endswith("_test"):
        sys.exit("Refusing to wipe a database whose name does not end in _test")

    with psycopg.connect(url, autocommit=True) as conn:
        migrate.reset(conn)
        migrate.up(conn)
        migrate.seed(conn)

    # Set before the app is imported; these win over backend/.env.
    os.environ["DATABASE_URL"] = url
    os.environ["APP_ENV"] = "test"
    os.environ.setdefault("JWT_SECRET", "e2e-secret-e2e-secret-e2e-secret-0123456789")

    factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    if args.demo:
        from seeds import demo

        asyncio.run(demo.run(reset=False), loop_factory=factory)

    loop = "asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto"
    uvicorn.run("app.main:app", host="127.0.0.1", port=args.port, loop=loop)


if __name__ == "__main__":
    main()
