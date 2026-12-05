"""Minimal dbmate-compatible migration runner.

Reads `migrations/*.sql`, runs each file's `-- migrate:up` section in its own transaction and
records the version in `schema_migrations` - the same table and format dbmate uses, so the
two tools can be mixed. Use it where the dbmate binary is not installed (local dev, tests).

    python scripts/migrate.py up        # apply pending migrations
    python scripts/migrate.py seed      # apply seeds/catalog.sql
    python scripts/migrate.py status    # list applied / pending
    python scripts/migrate.py reset     # DROP SCHEMA public, then up + seed (local/test only)

The database URL comes from --url, else DATABASE_URL (a .env file in backend/ is honoured).
"""

import argparse
import os
import re
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "migrations"
SEEDS = ROOT / "seeds"
_UP = re.compile(r"--\s*migrate:up\s*\n(.*?)(?:--\s*migrate:down|\Z)", re.S)


def migration_files() -> list[tuple[str, Path]]:
    files = sorted(MIGRATIONS.glob("*.sql"))
    return [(p.name.split("_", 1)[0], p) for p in files]


def up_section(path: Path) -> str:
    match = _UP.search(path.read_text(encoding="utf-8"))
    if not match:
        raise ValueError(f"{path.name}: no '-- migrate:up' section")
    return match.group(1)


def _ensure_table(conn: psycopg.Connection) -> None:
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version varchar(128) PRIMARY KEY)")


def applied_versions(conn: psycopg.Connection) -> set[str]:
    _ensure_table(conn)
    return {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}


def up(conn: psycopg.Connection) -> list[str]:
    done = applied_versions(conn)
    ran = []
    for version, path in migration_files():
        if version in done:
            continue
        with conn.transaction():
            conn.execute(up_section(path))  # type: ignore[arg-type]
            conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
        ran.append(path.name)
    return ran


def seed(conn: psycopg.Connection) -> None:
    with conn.transaction():
        conn.execute((SEEDS / "catalog.sql").read_text(encoding="utf-8"))  # type: ignore[arg-type]


def reset(conn: psycopg.Connection) -> None:
    with conn.transaction():
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")


def _database_url(cli_url: str | None) -> str:
    if cli_url:
        return cli_url
    env_file = ROOT / ".env"
    if "DATABASE_URL" not in os.environ and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("DATABASE_URL="):
                return line.split("=", 1)[1].strip()
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is not set (use --url or backend/.env)")
    return url


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("command", choices=["up", "seed", "status", "reset"])
    parser.add_argument("--url")
    args = parser.parse_args()

    with psycopg.connect(_database_url(args.url), autocommit=True) as conn:
        if args.command == "reset":
            if os.environ.get("APP_ENV") == "prod":
                sys.exit("Refusing to reset a production database")
            reset(conn)
            print("schema reset")
        if args.command in ("up", "reset"):
            ran = up(conn)
            print("applied: " + (", ".join(ran) if ran else "nothing to do"))
        if args.command in ("seed", "reset"):
            seed(conn)
            print("seeded catalog")
        if args.command == "status":
            done = applied_versions(conn)
            for version, path in migration_files():
                print(f"[{'x' if version in done else ' '}] {path.name}")


if __name__ == "__main__":
    main()
