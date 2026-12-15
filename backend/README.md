# Karigar API (backend)

FastAPI + PostgreSQL service for the Karigar marketplace. Layering (NFR-MNT-1):
`routers/` (HTTP, auth, validation) → `services/` (business rules, transactions) →
`repositories/` (SQL only). Errors are raised as domain errors in `core/errors.py` and
mapped to `{code, message}` JSON responses.

## Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/) (`pip install uv`)
- A PostgreSQL 15+ database: local Docker (`docker compose up db` from the repo root),
  any local Postgres, or the Supabase project

## Setup

```bash
cd backend
uv sync                       # creates .venv with app + dev dependencies
cp .env.example .env          # then edit DATABASE_URL and JWT_SECRET
uv run python scripts/migrate.py up     # apply migrations
uv run python scripts/migrate.py seed   # cities + service categories
uv run python -m app          # dev server on http://127.0.0.1:8000 (auto-reload)
```

Open http://127.0.0.1:8000/docs for the interactive API reference and
http://127.0.0.1:8000/api/health for the health check.

> **Windows:** psycopg's async driver needs the selector event loop. `python -m app` sets it
> for you. If you run uvicorn directly, add `--loop asyncio:SelectorEventLoop`.

## Migrations

Plain SQL files in `migrations/` in [dbmate](https://github.com/amacneil/dbmate) format
(`-- migrate:up` / `-- migrate:down`). Either tool works on the same `schema_migrations` table:

| Task | Without dbmate | With dbmate |
| --- | --- | --- |
| Apply pending | `python scripts/migrate.py up` | `dbmate --migrations-dir migrations up` |
| Show status | `python scripts/migrate.py status` | `dbmate --migrations-dir migrations status` |
| Wipe + rebuild + seed (local only) | `python scripts/migrate.py reset` | n/a |

Rules: never edit an applied migration; add a new numbered file. Keep migrations additive
(new columns nullable or with a default) so the running API survives a deploy.

## Demo data

```bash
uv run python -m seeds.demo            # 2 customers, 10 workers, jobs and bookings in every status
uv run python -m seeds.demo --reset    # delete the demo accounts' data and add it again
```

Sign in with the password `karigar123` (set `DEMO_PASSWORD` when seeding to use another):

| Account | Shows |
| --- | --- |
| `ayesha.demo@example.com` | Customer, Islamabad: a job with two bids, a booking to confirm, one to review |
| `omar.demo@example.com` | Customer, Lahore: a booking in progress, a cancelled one |
| `bilal.demo@example.com` | Plumber, Islamabad: reviews, a direct request to answer |
| `waseem.demo@example.com` | Plumber and painter, Lahore: a saved job, no bid on it yet |

The other workers are listed in `seeds/demo.py`. `--reset` never touches real accounts: if one has
dealings with a demo account, it stops and deletes nothing.

## Deleting an account

On request, the team makes the account anonymous (TBD-6). Finished bookings and reviews stay.

```bash
uv run python scripts/delete_account.py someone@example.com             # shows what would happen
uv run python scripts/delete_account.py someone@example.com --confirm   # cannot be undone
```

It uses `DATABASE_URL` and prints which database that is. First make sure the request comes from the
owner, for example through Help & support. An account with an active booking is refused.

## Settling a disagreement

When the customer and the worker cannot agree whether the work is done:

```bash
uv run python scripts/settle_booking.py 12 complete             # shows what would happen
uv run python scripts/settle_booking.py 12 complete --confirm   # or: reopen
```

## Tests and checks

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest                              # app + security tests; schema tests skip
TEST_DATABASE_URL=postgresql://... uv run pytest --cov=app   # + schema tests (wipes that DB!)
```

Test names start with the requirement they prove (`test_req_bid_3_...`) for the D7
traceability matrix.

Load test (50 users, NFR-PERF-5), against a server with the demo data:

```bash
uv run python scripts/e2e_server.py --demo      # wipes TEST_DATABASE_URL; serves on port 8001
uv run --group load locust -f tests/load/locustfile.py --headless -u 50 -r 5 -t 2m -H http://127.0.0.1:8001
```

It posts jobs and bids as the demo accounts; after running it against a real deployment, clear
them with `python -m seeds.demo --reset`.

Traceability matrix: run pytest with `--junitxml=test-results/pytest.xml` and both frontend suites,
then `uv run python scripts/traceability.py` writes `docs/traceability.md`.

After changing an endpoint, `uv run python scripts/export_openapi.py` updates `docs/openapi.json`.

## Production (Render)

- Build: `uv sync --frozen --no-dev` · Start:
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'`
- Health check path: `/api/health`
- Env vars: see `.env.example`; set `APP_ENV=prod` (enables the HTTPS redirect).
