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

## Tests and checks

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest                              # app + security tests; schema tests skip
TEST_DATABASE_URL=postgresql://... uv run pytest --cov=app   # + schema tests (wipes that DB!)
```

Test names start with the requirement they prove (`test_req_bid_3_...`) for the D7
traceability matrix.

## Production (Render)

- Build: `uv sync --frozen --no-dev` · Start:
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'`
- Health check path: `/api/health`
- Env vars: see `.env.example`; set `APP_ENV=prod` (enables the HTTPS redirect).
