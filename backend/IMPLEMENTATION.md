# Karigar backend: implementation state

A summary to hand to a new Claude session. It records what is built, the decisions already taken
and how the code is organised, so nothing needs to be worked out again. Update it at the end of
every feature (see the last section).

- **Project:** Karigar, a marketplace where customers post home-service jobs and workers bid on
  them. Requirements come from the SRS: `REQ-*` are requirements, `BR-*` business rules, `NFR-*`
  quality requirements, `TBD-*` open points.
- **Full plan:** the "Karigar — Implementation Guide & Roadmap" doc
  (https://claude.ai/artifact/Q3jZpYRLZHiTnuwBt7gGGZ). Read the relevant section with the docs
  tools only when a rule below is missing.
- **Team:** Hassaan (backend), Hamza (frontend/UI; the person working with Claude), Zaid (QA),
  Ghafoor (docs).
- **Order of work:** finish the whole backend, then build the frontend. GitHub, Supabase and
  Render are not set up yet; Hamza will do that.
- **Git:** set up by Hamza. Commit only when asked.

## Status

| Feature | Scope | State |
| --- | --- | --- |
| Foundation | App factory, configuration, database pool, error model, logging, migrations, seed data, CI, Docker | Done |
| F1 Auth | Register, login, `/auth/me`, login throttle, worker mode, guard for the worker side | Done. REQ-AUTH-10 and 11 (landing screen, logout) are frontend-only |
| F2 Profile | `GET/PUT /workers/me`, `PUT /workers/me/skills`, `GET /workers/{id}` | Done |
| F3 Catalog | `GET /categories`, `GET /cities` | Done |
| F4 Jobs | Post, my jobs, detail, cancel, feed, decline a direct request | Done |
| F5 Bids | Submit, list for a job (sorted), my bids | Done |
| F6 Accept | `POST /bids/{id}/accept`: transaction with locking, plus a 20-client concurrency test | Done |
| F7 Lifecycle | Booking list and detail, `PATCH /bookings/{id}/status` (transition table) | Done |
| F8 Reviews | Submit a review; rating recalculated in the same transaction | Done |
| F9 Search | `GET /workers` over the `v_worker_search` view | Done, with the Find workers screen |
| F10 Notifications | List, unread count, mark read, mark all read | Done, with the bell and the Notifications screen |
| F11 Saved jobs | List, save, unsave (save is idempotent) | Done, with save toggles and the Saved screen |
| Support | Help & support: FAQ screen, support requests (`/support/tickets`), answered by the team in Supabase | Done, with the Help screens (Account → Help & support) |
| Hardening | Cold-start banner, error boundary, safety notice, demo data, Playwright with axe, Locust, traceability script | Done. Results in `docs/test-report.md` |
| Account deletion | `scripts/delete_account.py` → `services/accounts.py` (TBD-6) | Done |
| Worker labels | English and Roman Urdu on worker screens, `frontend/src/i18n/labels.ts` | Done; wording still to be reviewed with workers |
| Documents | `docs/`: SDD, quick-start guides, test and sprint reports, usability check | Drafts; the team sections are open |
| Next step | Set up Render, Vercel and Supabase, and the migrate, keep-alive and backup workflows | **Next**; Hamza does this by hand |

## Stack

- **Language and web framework:** Python 3.12 (the local venv runs 3.13), FastAPI 0.165, Pydantic 2.14, pydantic-settings.
- **Database driver:** psycopg 3.3 async with psycopg-pool. Rows come back as dicts; the codebase uses plain SQL, no ORM.
- **Passwords and tokens:** argon2-cffi (Argon2id) and PyJWT (HS256).
- **Tooling:** uv; ruff (line length 100; rules E, F, I, B, UP, ASYNC, S, SIM); pytest with pytest-asyncio (auto mode) and httpx's ASGITransport.
- **Database:** PostgreSQL 16 in CI and Docker; Supabase in production, which means Row Level Security is enabled with no policies. Migrations use dbmate's file format (`-- migrate:up` / `-- migrate:down`), run by `scripts/migrate.py`.
- **Hosting:** Render, a single instance, so the in-memory throttle is acceptable.

## Layout (`backend/`)

```
app/main.py            create_app(): lifespan opens the DB pool, middleware, routers under /api
app/__main__.py        `python -m app`: dev server (Windows-safe event loop)
app/core/config.py     Settings (env / .env); get_settings() is cached
app/core/db.py         Database: open/close, connection(), transaction(), ping(); Conn type
app/core/errors.py     AppError family + handlers; SELF_DEALING constraint map
app/core/security.py   Argon2 hashing (async helpers), JWT issue/decode, TokenClaims
app/core/deps.py       get_db, get_login_throttle, current_user, require_worker
app/core/throttle.py   LoginThrottle (in-memory)
app/core/logging.py    request log + Server-Timing; HTTPS redirect in prod
app/routers/*.py       HTTP only: parse, call service, return schema
app/services/*.py      business rules + transactions; raise domain errors, never HTTP
app/repositories/*.py  SQL only
app/schemas/*.py       Pydantic request/response models
migrations/001_init.sql, 002_indexes.sql    schema (edit in place until first real deploy)
seeds/catalog.sql      6 cities, 6 categories (upsert)
seeds/demo.py          demo accounts through the services; `python -m seeds.demo [--reset]`
scripts/migrate.py     up | seed | status | reset (reset refused when APP_ENV=prod)
scripts/e2e_server.py  API on a wiped TEST_DATABASE_URL, for Playwright and Locust
scripts/delete_account.py  anonymises an account on request; a dry run without --confirm
scripts/export_openapi.py  the API description -> docs/openapi.json
scripts/traceability.py  test results -> docs/traceability.md
tests/                 see Testing
```

## Conventions (follow these in new features)

- **Layers:** router → service → repository. Routers hold no logic. Services own every
  transaction (`async with db.transaction() as conn`) and raise domain errors. Repositories
  contain SQL only.
- **Errors:** raise one of the following.

  | Error | Status |
  | --- | --- |
  | `Unauthenticated` | 401 |
  | `Forbidden` | 403 |
  | `NotFound` | 404 |
  | `Conflict` | 409 |
  | `RuleViolation` | 422 |
  | `TooManyRequests` | 429 |

  Each takes `(code, message, fields=?, headers=?)`. The response body is
  `{code, message, fields?}`. Messages are plain language for end users. Validation errors come
  back as 422 `VALIDATION_ERROR` with a message for each field, and the rejected input is never
  echoed. Anything unexpected becomes a 500 `INTERNAL_ERROR` that exposes no internals.
- **Rules live in two places:** a service checks a rule first and gives a friendly message. The
  same rule is also a database constraint, as the last line of defence. Unique violations are
  caught in the repository and turned into `Conflict`. An example is `EMAIL_TAKEN`.
- **Argon2 is slow on purpose.** Hash or verify before taking a pooled connection, never inside a
  transaction.
- **Pagination:** use `Page[T]` and `PageParams` from `schemas/common.py`; the page size is at most 20.
- **Tests:** test names carry the requirement ID, for example
  `test_req_bid_3_...` or `test_br_1_...`. Never use `assert` in app code (ruff S101); raise
  `RuntimeError` for impossible states.
- **Phone numbers** are stored as `+923XXXXXXXXX`. The input can be `03XXXXXXXXX` or that same
  `+923…` form. **E-mails** are stored lower-cased and unique regardless of case.

## Decisions already taken (do not revisit)

### Accounts and roles (BR-1, revised)

One account can act on both sides of the marketplace.

- Every account can act as a customer. Customer endpoints only need `current_user`.
- **Worker mode** is on once the account has a `worker_profiles` row. The row is created at
  sign-up when `role=WORKER`, or later by `POST /api/workers/me`. That call is idempotent and
  returns a fresh token.
- The JWT claims are `sub`, `wrk` (worker mode on, a boolean), `iat` and `exp`.
  `require_worker` returns 403 `NOT_A_WORKER` when `wrk` is false.
- `users.registered_as` keeps the sign-up choice, for analytics and the toggle's default
  position. `UserOut` carries both `registered_as` and `is_worker`.
- The Customer/Worker toggle is frontend-only. The server never tracks which side is active.

### No self-dealing

The database blocks these, and services must also check them with their own error code:

| Rule | Database guard | Service error to add |
| --- | --- | --- |
| No bid on your own job | Trigger `no_self_bid` | F5: `OWN_JOB` (done) |
| No direct request to yourself | Check `no_self_direct` | F4: `OWN_ACCOUNT` (done) |
| No self-booking | Check `no_self_booking` | F6: `OWN_JOB` (done) |
| No self-review | Check `no_self_review` | F8: `SELF_REVIEW` (done) |

If one of these reaches the database anyway, `errors.SELF_DEALING` turns it into a 422.
**F4 note:** the worker job feed must leave out the worker's own jobs.

### Authentication (F1)

- `POST /auth/register` returns 201 with a token, so the user is signed in straight away. This
  departs from the SRS diagram (Fig. 12) on purpose.
- An unknown e-mail and a wrong password return the same 401 `INVALID_CREDENTIALS`. Verifying
  takes the same time in both cases (a dummy hash is checked for unknown e-mails).
- **Throttle:** 5 failed logins for one e-mail within 10 minutes → 429 `LOGIN_THROTTLED` with
  `Retry-After: 60`.
  - It is a delay, not a lock (BR-15).
  - It lives in memory, so a restart resets it.
  - CORS exposes `Retry-After` so the browser can read it.
- Logout happens on the client only: there is no logout endpoint.
- Passwords need at least 8 and at most 128 characters, with at least one letter and one digit.
- Hashes are upgraded at login when the Argon2 settings change.
- A valid token for a user who no longer exists gets 401 `SESSION_EXPIRED`.

### Home city (`PATCH /auth/me`)

- Any account changes its city with `PATCH /api/auth/me` `{city_id}` (returns `UserOut`). It
  is the only way to change city; `PUT /workers/me` refuses `city_id`.
- **For a customer** the city is only the default when posting; each job keeps its own
  `city_id`, and jobs can be posted in any city. Open jobs and bookings carry on after a move.
- **For a worker** it is also where they work (BR-3, BR-12). One transaction, with the worker
  profile locked `FOR UPDATE` (`services/auth.update_account` → `workers.leave_city`):
  - an unknown city → 422 `UNKNOWN_CITY`; the same city → nothing happens;
  - a SCHEDULED, IN_PROGRESS or AWAITING_CONFIRMATION booking as the worker on a job in another city → 409
    `ACTIVE_BOOKINGS` (finish or cancel it first), and nothing changes;
  - open jobs left behind are locked `FOR UPDATE` first, then: pending bids there become
    REJECTED and the customer gets `BID_WITHDRAWN`; open direct requests there are declined
    with the note "The worker has moved to another city." and the customer gets
    `DIRECT_DECLINED` (both ref JOB).
  - Placing a bid and posting a direct request hold the profile `FOR SHARE`, so neither can
    slip past a move half-way.

### Worker profiles (F2)

- `PUT /workers/me` is a partial update: send any of `bio`, `experience_years`,
  `availability`. At least one is required. Unknown fields such as `avg_rating` or `city_id`
  get a 422 (REQ-PROF-5).
- `PUT /workers/me/skills` replaces the whole list in one transaction, with the profile row
  locked. An empty list removes all skills. The same trade twice, an unknown trade or a rate
  outside 1 to 100000 gets a 422 and changes nothing.
- `GET /workers/{id}` is open to any signed-in user.
  - It returns 404 `WORKER_NOT_FOUND` unless the worker has at least one skill. The owner can
    always see their own, as a preview.
  - It includes the 5 newest reviews, with the reviewer's first name only. There is no phone
    number.
- `avg_rating` is always returned rounded to 1 decimal (BR-13).

### Jobs (F4)

- **Posting:**
  - Any account can post (`current_user`).
  - A DIRECT job needs `target_worker_id`; a PUBLIC job must not have one. Breaking this gives a
    422 with the message under field `_`.
  - The direct target must have the job's trade, be in the job's city and not be OFFLINE
    (BR-12), otherwise 409 `TARGET_UNAVAILABLE` with the reason under `target_worker_id`. A
    BUSY worker is allowed. The customer's own city does not matter, only the job's.
  - An account that is not a worker gets 422 `UNKNOWN_WORKER`. A request to yourself gets 422
    `OWN_ACCOUNT`.
  - The target's profile row is locked `FOR SHARE` while the job is saved.
- **The feed lives in F4.** The SRS lists it under F5, but workers land on it after login
  (REQ-AUTH-10).
  - It shows OPEN public jobs in the worker's city and trades, plus OPEN direct requests to the
    worker, newest first. It never shows the worker's own jobs.
  - It takes an optional `?category_id=` filter and is paginated.
- **Who can see a job** (`services/jobs.can_see`):
  - its owner;
  - the target of a direct job;
  - a matching worker, while a public job is OPEN;
  - anyone who has bid on it or is booked on it.

  Anyone else gets 404 `JOB_NOT_FOUND`, so job ids reveal nothing.
- **`JobOut`** carries `is_owner` and `has_bid`.
  - `bid_count` is filled only for the owner (BR-5).
  - `address_detail` is filled only for the owner or the booked worker (BR-10).
- **Cancel:**
  - Owner only, otherwise 403 `NOT_OWNER`. Only while OPEN, otherwise 409 `JOB_NOT_OPEN`.
  - Pending bids become REJECTED. Those bidders, and a direct job's target, get
    `JOB_CANCELLED`.
  - `cancel_note` stays null.
- **Decline:**
  - Only the target of an OPEN direct job. A worker who can't see the job gets 404; one who can
    see it but isn't the target gets 403 `NOT_TARGET`.
  - The body is optional: `{note}`, up to 200 characters.
  - The job becomes CANCELLED with that note, or with the default "The worker declined this
    request." A non-null `cancel_note` therefore means the job was declined.
  - Pending bids become REJECTED, and the customer gets `DIRECT_DECLINED`.
- **Locking:** status changes lock the job row (`SELECT … FOR UPDATE`). Cancels sent at the same
  time succeed exactly once.
- **Notifications are already written**, in the same transaction as the change:
  `DIRECT_REQUEST`, `JOB_CANCELLED`, `DIRECT_DECLINED`, each with `ref_type` JOB. They go
  through `repositories/notifications.py`. F10 only needs to add the read side.
- `JobOut.booking_id` is filled once a bid is accepted, for the customer and the booked worker
  only.

### Bids (F5)

- **Submit** (`POST /jobs/{id}/bids`, worker mode). Checks, in order:
  - job unknown, or someone else's direct job → 404 `JOB_NOT_FOUND`;
  - own job → 422 `OWN_JOB`;
  - public job outside the worker's city or trades → 403 `NOT_MATCHED` (BR-3);
  - job not OPEN → 409 `JOB_NOT_OPEN`;
  - already bid → 409 `DUPLICATE_BID` (BR-4). A race is caught by `one_bid_per_worker`.
- The worker's profile, then the job row, are held `FOR SHARE` while the bid is saved. The
  profile lock keeps a city change out; the job lock means a bid never lands on a job that an
  accept, cancel or decline (all `FOR UPDATE`) has just closed.
- Worker availability does not block bidding. The target of a direct job may bid on it.
- `BidIn` forbids unknown fields (the client cannot set `status`). A blank note becomes null.
- The customer gets `NEW_BID` with `ref_type` JOB.
- **A job's bids** (`GET /jobs/{id}/bids`): customer only; a bidder who can see the job gets
  403 `NOT_OWNER`, anyone else 404. `?sort=price` (default), `eta` or `rating`; paginated. Each
  bid carries the worker's name, rating (1 decimal), experience and availability, no phone.
- **My bids** (`GET /bids/mine`, worker mode): newest first, optional `?status=`, each with a
  job summary and `booking_id` once accepted.

### Declining a bid and asking for less

- All three lock the job `FOR UPDATE`, as an accept does, and need an OPEN job and a PENDING bid.
- `POST /bids/{id}/decline` (customer): the bid becomes REJECTED for good; the job stays open.
  `BID_DECLINED` (ref BID) to the worker. `JobOut.my_bid_status` tells the worker's screens.
- `POST /bids/{id}/price-requests` with `{amount, note?}` (customer) → 201 `BidOut`. Not below the
  bid → 422 `PRICE_NOT_LOWER`; the last one not answered → 409 `PRICE_REQUEST_OPEN`; a fourth → 409
  `PRICE_REQUEST_LIMIT`. `PRICE_REQUEST` (ref BID) to the worker.
- `POST /bids/{id}/price-answer` with `{answer: AGREED | NEW_PRICE | KEPT, amount?}` (the bidder) →
  `MyBidOut`. `amount` only for NEW_PRICE, strictly between the two prices (422
  `PRICE_OUT_OF_RANGE`); nothing to answer → 409 `NO_PRICE_REQUEST`. `PRICE_ANSWER` (ref JOB) to the
  customer. It never books: the customer still accepts the bid.
- `bid_price_requests` (`008`) keeps every round; the bid itself holds the current price.
- A job's bids list declined ones last; my bids list those with a request to answer first.

### Accept (F6)

- `POST /bids/{id}/accept` returns 201 `BookingOut`. One transaction, the job locked
  `FOR UPDATE`, the bid read after the lock.
- Unknown bid, or a caller who is neither the customer nor the bidder → 404 `BID_NOT_FOUND`;
  the bidder → 403 `NOT_OWNER` (the guide's sketch says `NOT_YOUR_JOB`; `NOT_OWNER` matches
  F4). Job not OPEN → 409 `JOB_NOT_OPEN`; bid not PENDING → 409 `BID_NOT_PENDING`.
- Effects: booking SCHEDULED at the bid's amount and fee type; the bid ACCEPTED; every other
  pending bid REJECTED; job IN_PROGRESS; `BID_ACCEPTED` (ref BOOKING) to the winner and
  `BID_NOT_CHOSEN` (ref JOB) to the others.

### Booking lifecycle (F7)

- Only the booking's two parties see it; anyone else gets 404 `BOOKING_NOT_FOUND`. The side
  is taken from the booking, not the token, so no worker-mode guard is needed.
- `BookingOut` carries both parties' names and phones and the job address (REQ-BOOK-6), plus
  `my_role`, `allowed_actions` (the moves the caller may make now), `review` and `can_review`.
  `cancelled_by` is reported as `CUSTOMER` or `WORKER`.
- `GET /bookings`: both sides by default, `?side=CUSTOMER|WORKER`, `?status=`, paginated,
  newest first.
- `PATCH /bookings/{id}/status` with `{status, reason?}`. The transition table
  (`services/bookings.TRANSITIONS`):

  | From → to | Who |
  | --- | --- |
  | SCHEDULED → IN_PROGRESS | worker |
  | IN_PROGRESS → AWAITING_CONFIRMATION | worker |
  | AWAITING_CONFIRMATION → COMPLETED | customer |
  | AWAITING_CONFIRMATION → IN_PROGRESS | customer |
  | SCHEDULED → CANCELLED | either |
  | IN_PROGRESS → CANCELLED | either |

  - A pair not in the table → 409 `INVALID_TRANSITION`, with a message for the case.
  - An allowed pair for the wrong side → 403 `NOT_ALLOWED`.
  - `reason` is required (1 to 200 characters, trimmed) for CANCELLED and for sending work back
    (AWAITING_CONFIRMATION → IN_PROGRESS, kept as `not_done_reason`), and refused otherwise;
    errors are reported under field `reason`.
- The booking row is locked `FOR UPDATE`, and the UPDATE also checks the old status.
- COMPLETED and CANCELLED set the job to the same status; the job's `cancel_note` stays null.
- Notifications (ref BOOKING) go to the other party: `BOOKING_STARTED`, `BOOKING_DONE`,
  `BOOKING_NOT_DONE`, `BOOKING_CONFIRMED`, `BOOKING_CANCELLED`.
- `complete_overdue` completes bookings 48 hours after `done_at` (`CONFIRM_WITHIN`), and sends
  `BOOKING_COMPLETED` to the customer and `BOOKING_CONFIRMED` to the worker. `app/sweeper.py` runs it
  at startup and every 5 minutes; rows locked by another process are skipped.
- `settle` is for the team (`scripts/settle_booking.py`): complete, or reopen if there is no review.

### Reviews (F8)

- `POST /bookings/{id}/review` with `{rating 1..5, comment? ≤500}` returns 201 `ReviewOut`.
- Not a party → 404; the worker → 403 `NOT_CUSTOMER`; booking not COMPLETED → 409
  `BOOKING_NOT_COMPLETED`; second review → 409 `ALREADY_REVIEWED` (constraint as backstop).
- The booking is locked, then `repositories/reviews.recalculate_rating` locks the worker profile
  in its own statement **before** recounting. Under READ COMMITTED this makes simultaneous
  reviews of one worker all count; a single UPDATE with a subquery could miss one.
- The worker gets `REVIEW_POSTED` (ref REVIEW).

### Worker search (F9)

- `GET /workers` is open to any signed-in user. Filters, all optional: `category_id`, `city_id`,
  `min_rating` (0 to 5), `available_only` (AVAILABLE only); `sort=rating` (default:
  `avg_rating DESC, rating_count DESC`) or `rate` (`hourly_rate ASC`), from a fixed lookup in
  `repositories/workers.SEARCH_ORDER`. Paginated; the client shows pages of 10.
- One row per worker (the view has one per skill, grouped in SQL). `hourly_rate` is the rate
  for the trade searched for, or the worker's lowest rate without one. `skills` lists all trades.
- Only workers with at least one skill; never the caller. No phone (BR-10).
- `min_rating` compares the rating as shown, rounded to 1 decimal (BR-13): 4.25 passes 4.3.
- An unknown trade or city → 422 `UNKNOWN_CATEGORY` / `UNKNOWN_CITY`. No city means every city;
  the client defaults the filter to the user's own city.

### Notifications read side (F10)

- Per account, not per side. `GET /notifications` (`?unread_only=`, paginated, newest first),
  `GET /notifications/unread-count` → `{unread}`, `POST /notifications/{id}/read` →
  `NotificationOut` (idempotent), `POST /notifications/read-all` → `{updated}`.
- Someone else's or an unknown id → 404 `NOTIFICATION_NOT_FOUND`.
- Client: the bell polls the count every 30 s while the tab is visible, and on every screen
  change (`frontend/src/notifications/UnreadProvider.tsx`). Opening a notification marks it
  read and goes to its job, booking or (for `REVIEW`) the worker's own profile, switching the
  Hire/Work side to match the type (`notifications/meta.ts`).

### Saved jobs (F11)

- Worker mode. `PUT /saved-jobs/{job_id}` and `DELETE` both return 204 and are idempotent.
- Save: already saved → 204, whatever the job's state now. Otherwise the job must be visible to
  the worker (`jobs.can_see`, else 404 `JOB_NOT_FOUND`), not their own (422 `OWN_JOB`) and
  OPEN (409 `JOB_NOT_OPEN`).
- `GET /saved-jobs` → `Page[SavedJobOut]` `{saved_at, available, job}`, most recently saved
  first. Closed jobs stay until removed, with `available = false` (REQ-SAVE-4). The job
  follows the usual `JobOut` rules (address hidden, no bid count).
- `JobOut.is_saved` (from `saved_at` in the shared job query) drives the save toggle in the
  feed and on the job page.

### Account deletion (TBD-6)

- No endpoint: the team runs `scripts/delete_account.py <email> [--confirm]`. The FAQ tells users to
  ask through a support request.
- `services/accounts.delete_account`, one transaction, locks the profile, then the user row, then
  the open jobs involved. A SCHEDULED, IN_PROGRESS or AWAITING_CONFIRMATION booking on either side → `ACTIVE_BOOKINGS`.
- Own open jobs are cancelled, direct requests to them declined and their pending bids withdrawn,
  with the usual notifications to the other side.
- The `users` row stays: name "Deleted user", e-mail `deleted-<id>@deleted.invalid`, `phone` NULL,
  an unusable password hash, `deleted_at` set. Bio, skills, addresses, saved jobs, notifications and
  support tickets go. Bookings, bids, reviews and the rating stay.
- `PartyOut.phone` is therefore nullable. `users_repo.get_by_id` ignores deleted accounts, and
  `hold_active`, `lock_profile` and the support `lock_user` refuse them, because a token outlives
  its account by up to 24 hours.

### Help & support (not in the SRS; added at Hamza's request)

- Any signed-in account, per account rather than per side. `POST /support/tickets`
  `{topic, subject 3..100, message 10..2000, booking_id?}` → 201 `TicketOut`; `GET` list
  (newest first, paginated) and `GET /support/tickets/{id}`. `TicketIn` forbids unknown fields,
  so a client cannot set `status` or `reply`.
- Topics: ACCOUNT, JOB, BOOKING, PAYMENT, SAFETY, APP_PROBLEM, OTHER. Status: OPEN,
  IN_PROGRESS, RESOLVED.
- `booking_id` must be one of the caller's bookings, else 404 `BOOKING_NOT_FOUND`. Someone
  else's ticket → 404 `TICKET_NOT_FOUND`.
- At most 5 unresolved tickets per user → 409 `TOO_MANY_OPEN_TICKETS`. The user row is locked
  `FOR NO KEY UPDATE` while counting, so the cap holds under concurrent sends.
- **There is no staff role.** The team answers in the Supabase dashboard by setting `status`
  and `reply` on `support_tickets`; a trigger updates `updated_at`.
- **Notifications** (`004_support_notifications.sql`): trigger `support_tickets_notify` writes
  one per edit, ref `TICKET`: `SUPPORT_REPLY` for a new or changed non-blank reply (wins over a
  status change in the same edit), else `SUPPORT_IN_PROGRESS` / `SUPPORT_RESOLVED` on that
  status change. Back to OPEN or clearing the reply sends nothing. The wording is in the
  trigger, not `notification_templates.py` (which lists the types). Not tied to a side; the
  client opens `/help/requests/{id}`.
- The FAQ text lives in `frontend/src/support/faq.ts` and describes the rules in this file:
  update it when a rule changes.

### Notification templates

All types and messages live in `services/notification_templates.py`. Messages to workers lead
with a short Roman Urdu phrase. Use it for every new notification.

### Locked TBD resolutions

| TBD | Resolution |
| --- | --- |
| 1 | Jobs never expire |
| 2 | Argon2id with m=19456 KiB, t=2, p=1 |
| 3 | The client polls notifications every 30 s |
| 4 | `eta_minutes` must be one of 30, 60, 120, 240, 480, 1440 |
| 5 | Categories and cities as seeded |
| 6 | Deleting an account anonymises it |
| 7 | Weekly `pg_dump` backup |
| 8 | 24-hour token, no refresh token |
| 9 | Load test in W7: Locust with 50 users |

### Other decisions

- Declining a direct job also rejects any pending bid on it.
- The job address (`address_detail`) and the phone numbers are hidden until a booking exists (BR-10).
  `v_worker_search` has no phone column.

## Schema summary (`migrations/001_init.sql`)

- **Enums:**
  - `user_role` (CUSTOMER, WORKER)
  - `availability` (AVAILABLE, BUSY, OFFLINE)
  - `job_visibility` (PUBLIC, DIRECT)
  - `job_status` (OPEN, IN_PROGRESS, COMPLETED, CANCELLED)
  - `fee_type` (FLAT, HOURLY)
  - `bid_status` (PENDING, ACCEPTED, REJECTED)
  - `booking_status` (SCHEDULED, IN_PROGRESS, AWAITING_CONFIRMATION (`006`), COMPLETED, CANCELLED)
- **Tables:**
  - `cities`, `service_categories`
  - `users`: `registered_as`; phone CHECK (NULL only with `deleted_at`, `005_account_deletion.sql`); unique `lower(email)`
  - `worker_profiles`: `user_id` is the primary key; columns `bio`, `experience_years`, `availability` (default OFFLINE), `avg_rating`, `rating_count`
  - `worker_skills`: primary key (worker, category); `hourly_rate` 1 to 100000
  - `jobs`: constraints `direct_has_target` and `no_self_direct`; plus `cancel_note`
  - `bids`: `one_bid_per_worker`, the `eta` CHECK, the `no_self_bid` trigger
  - `bid_price_requests` (`008_price_requests.sql`): primary key (bid, round 1 to 3); `one_open_price_request`, `asks_for_less`, `answer_matches_price`
  - `bookings`: unique `job_id` and `bid_id`; `cancel_recorded`, `started_recorded`, `completed_recorded`, `no_self_booking`; plus `cancelled_at`, and `done_at`, `not_done_reason`, `done_recorded` (`007`)
  - `reviews`: `one_review_per_booking`, rating 1 to 5, `no_self_review`
  - `notifications`: `ref_type` CHECK (TICKET added in `004`), `ref_complete`
  - `saved_jobs`: primary key (worker, job)
  - `support_tickets` (`003_support.sql`): topic and status CHECKs, optional `booking_id`
    (`ON DELETE SET NULL`), `reply`, `updated_at` kept by trigger `support_tickets_touch`;
    indexes `support_user_idx` and the partial `support_queue_idx` (unresolved, oldest first)
- **Indexes and view (`002_indexes.sql`):** indexes for the job feed, direct requests, a
  customer's jobs, bids, bookings, reviews, skills, ratings, `users_city_idx`, notifications and
  unread notifications. View `v_worker_search` has one row per worker skill.

## Endpoints

| Endpoint | Auth | Notes |
| --- | --- | --- |
| `GET /api/health` | none | 503 if the database is down |
| `POST /api/auth/register` | none | 201 `AuthOut`; 409 `EMAIL_TAKEN`; 422 `UNKNOWN_CITY` |
| `POST /api/auth/login` | none | `AuthOut`; 401; 429 |
| `GET /api/auth/me` | user | `UserOut` |
| `PATCH /api/auth/me` | user | `{city_id}` → `UserOut`; 409 `ACTIVE_BOOKINGS` (workers); 422 `UNKNOWN_CITY` |
| `GET /api/cities` | none | Public: the registration form needs it. `Cache-Control: public, max-age=3600` |
| `GET /api/categories` | user | `Cache-Control: private, max-age=3600` |
| `POST /api/workers/me` | user | Turns on worker mode; returns `AuthOut` |
| `GET /api/workers/me` | worker | `WorkerProfileOut` |
| `PUT /api/workers/me` | worker | Partial update of bio, experience and availability |
| `PUT /api/workers/me/skills` | worker | `{skills: [{category_id, hourly_rate}]}` replaces the list |
| `GET /api/workers/{id}` | user | `PublicWorkerProfileOut`; 404 if the worker has no skills |
| `POST /api/jobs` | user | 201 `JobOut`; 409 `TARGET_UNAVAILABLE`; 422 |
| `GET /api/jobs/mine` | user | `Page[JobOut]`, newest first, with `bid_count`; `?page=&size=` (size at most 20) |
| `GET /api/jobs/feed` | worker | `Page[JobOut]`; `?category_id=&page=&size=` |
| `GET /api/jobs/{id}` | user | `JobOut`, or 404 if the job is not visible to the caller |
| `POST /api/jobs/{id}/cancel` | user (owner) | 403 `NOT_OWNER`; 409 `JOB_NOT_OPEN` |
| `POST /api/jobs/{id}/decline` | worker (target) | Optional body `{note}`; 403 `NOT_TARGET`; 409 |
| `POST /api/jobs/{id}/bids` | worker | 201 `BidOut`; 403 `NOT_MATCHED`; 404; 409 `JOB_NOT_OPEN` / `DUPLICATE_BID`; 422 `OWN_JOB` |
| `GET /api/jobs/{id}/bids` | user (owner) | `Page[BidOut]`; `?sort=price\|eta\|rating&page=&size=`; 403 `NOT_OWNER`; 404 |
| `GET /api/bids/mine` | worker | `Page[MyBidOut]`; `?status=&page=&size=` |
| `POST /api/bids/{id}/accept` | user (owner) | 201 `BookingOut`; 403; 404 `BID_NOT_FOUND`; 409 `JOB_NOT_OPEN` / `BID_NOT_PENDING` |
| `GET /api/bookings` | user | `Page[BookingOut]`; `?side=&status=&page=&size=` |
| `GET /api/bookings/{id}` | user (party) | `BookingOut`; 404 `BOOKING_NOT_FOUND` |
| `PATCH /api/bookings/{id}/status` | user (party) | `{status, reason?}`; 403 `NOT_ALLOWED`; 409 `INVALID_TRANSITION`; 422 |
| `POST /api/bookings/{id}/review` | user (customer) | 201 `ReviewOut`; 403 `NOT_CUSTOMER`; 409 `BOOKING_NOT_COMPLETED` / `ALREADY_REVIEWED`; 422 |
| `GET /api/workers` | user | `Page[WorkerSearchItem]`; `?category_id=&city_id=&min_rating=&available_only=&sort=rating\|rate&page=&size=`; 422 |
| `GET /api/notifications` | user | `Page[NotificationOut]`; `?unread_only=&page=&size=` |
| `GET /api/notifications/unread-count` | user | `{unread}` |
| `POST /api/notifications/{id}/read` | user (owner) | `NotificationOut`; 404 `NOTIFICATION_NOT_FOUND` |
| `POST /api/notifications/read-all` | user | `{updated}` |
| `GET /api/saved-jobs` | worker | `Page[SavedJobOut]`; `?page=&size=` |
| `PUT /api/saved-jobs/{job_id}` | worker | 204; 404 `JOB_NOT_FOUND`; 409 `JOB_NOT_OPEN`; 422 `OWN_JOB` |
| `DELETE /api/saved-jobs/{job_id}` | worker | 204, saved or not |
| `POST /api/support/tickets` | user | 201 `TicketOut`; 404 `BOOKING_NOT_FOUND`; 409 `TOO_MANY_OPEN_TICKETS`; 422 |
| `GET /api/support/tickets` | user | `Page[TicketOut]`; `?page=&size=` |
| `GET /api/support/tickets/{id}` | user (owner) | `TicketOut`; 404 `TICKET_NOT_FOUND` |

## Running it (Windows notes)

- **Install:** `cd backend && uv sync`. Copy `.env.example` to `.env`.
- **Migrate and seed:** `uv run python scripts/migrate.py up && uv run python scripts/migrate.py seed`.
- **Dev server:** `uv run python -m app`. Do not run plain `uvicorn` on Windows: psycopg's async
  driver needs `--loop asyncio:SelectorEventLoop`, which `python -m app` sets.
- **Lint:** `uv run ruff check . && uv run ruff format --check .`
- **Tests:** `uv run pytest --cov=app`.
  - Tests marked `db` need `TEST_DATABASE_URL` pointing at a disposable database, which they
    wipe. Without it they skip.
  - The `pytest_asyncio_loop_factories` hook in `tests/conftest.py` selects the selector event
    loop on Windows.
- **Local Postgres:** PostgreSQL 18 runs as a Windows service on port 5432; Hamza has the
  password. The `karigar_test` database exists on it for the test suite; point
  `TEST_DATABASE_URL` at it (same credentials, database `karigar_test`).

## Testing

- `conftest.py` provides these fixtures:
  - `client`: a fake database, with no Postgres.
  - `customer_headers`: a token for user 1 with `wrk=False`.
  - `worker_headers`: a token for user 2 with `wrk=True`.
  - `db_app` / `db_client`: the real app on `TEST_DATABASE_URL`. The schema is rebuilt once per
    run, and every test starts with no accounts.
- **Test files:**

  | File | Covers |
  | --- | --- |
  | `test_security.py` | Hashing and tokens |
  | `test_app.py` | Health, errors, CORS, catalog |
  | `test_auth_rules.py` | Field rules, throttle, guards; no database |
  | `test_auth_api.py` | F1 end to end, including worker mode |
  | `test_schema.py` | Database constraints, including the self-dealing rules |
  | `test_self_dealing_api.py` | A constraint violation becomes a 422 |
  | `test_workers_api.py` | F2 end to end |
  | `test_jobs_api.py` | F4 end to end, including the feed, visibility, cancel and decline |
  | `test_bids_api.py` | F5 end to end, including BR-3, BR-4 (with a race) and BR-5 |
  | `test_bookings_api.py` | F6 and F7: accept, the 20-client accept race, all 32 transition cases, list and detail |
  | `test_reviews_api.py` | F8: BR-9, BR-13 (5, 4, 4 → 4.33 shown as 4.3), simultaneous reviews |
  | `test_city_change_api.py` | `PATCH /auth/me`: customers move freely; workers' feed and bidding follow, leftovers withdrawn, active booking blocks, race with a bid |
  | `test_booking_rules.py` | F5 to F8 request models, transition table and templates; no database |
  | `test_search_api.py` | F9: one row per worker, trade/city/rating/availability filters, both sorts, pages, 422s |
  | `test_notifications_api.py` | F10: order, unread count, mark one (idempotent) and all, owner only |
  | `test_saved_jobs_api.py` | F11: save/list/flags, idempotent save and unsave, closed jobs flagged, visibility, own job |
  | `test_support_api.py` | Support: send/list/open, team reply shown, owner only, booking link, field rules, the open-ticket cap and its race, notifications on team edits |
  | `test_account_deletion.py` | TBD-6: what goes, what stays, old token and password, active bookings, open work, dry run |
  | `test_architecture.py` | Layering, OpenAPI coverage, HTTPS redirect; no database |
  | `test_demo_seed.py` | The demo data covers every status; a reset leaves real accounts alone |
  | `load/locustfile.py` | Locust, not pytest: 50 users, p95 targets |
  | `factories.py` | Helpers: `register`, `worker(skills, availability)`, `post_job`, `job_payload`, `place_bid`, `accept`, `change_status`, `booked(status=…)`, `notifications`, `add_bid` (SQL, skips F5 checks) and `sql` |

- The `factories.py` helpers build data through the real API. `add_bid` inserts with SQL, for
  setups that must skip the F5 checks (such as 20 bidders without skills).
- To test a guard without a real endpoint, use `app.add_api_route("/api/_test/...")` inside the
  test.

## Keeping this file current

At the end of each feature:

- Update the Status table and the Endpoints table.
- Add any new decision under "Decisions already taken".
- Note any schema change.

Keep it short. It is a map; details live in the code and the guide.
