# Karigar software design document (D4, draft)

Version 1.0 draft, 14 December 2026. Team: Hassaan (backend), Hamza (frontend), Zaid (QA),
Ghafoor (requirements and documents).

This document says how Karigar is built and why. What it must do is in the SRS v1.0; identifiers
such as REQ-BID-3, BR-4, NFR-SEC-1 and TBD-6 refer to it. The system described here is built and
tested, but not yet deployed.

## 1. What the system does

Karigar connects people who need a home repair with local workers. A customer posts a job. Workers
in the same city and trade send a price and an arrival time. The customer accepts one bid, which
creates a booking and shows each side the other's phone number. When the work is done, the customer
leaves a review.

Payment, chat, maps and ID checks are outside version 1.0.

## 2. Architecture

```mermaid
flowchart LR
  B["Browser<br/>React single-page app"] -->|"HTTPS, JSON, bearer token"| A["API<br/>FastAPI on Render"]
  V["Vercel<br/>static files"] -.->|"loads the app"| B
  A -->|"SQL over TLS"| D[("PostgreSQL<br/>on Supabase")]
  T["Karigar team"] -->|"answers support requests"| D
```

There are three parts, each deployed separately: the client, the API and the database.

| Part | Built with | Job |
| --- | --- | --- |
| Client | React 19, TypeScript, Vite, Tailwind CSS 4 | Every screen; checks forms before sending them |
| API | Python 3.12, FastAPI, Pydantic, psycopg 3 | Business rules, permissions, transactions |
| Database | PostgreSQL 16 | Stores the data and enforces the rules that must never break |

### 2.1 Inside the API

Every request passes through the same layers (NFR-MNT-1):

```mermaid
flowchart LR
  R["Router<br/>token, input checks"] --> S["Service<br/>rules, one transaction"] --> P["Repository<br/>SQL only"] --> D[("Database")]
```

A service raises an error such as "job not open" without knowing about HTTP. One handler turns these
errors into status codes. An automated test checks that SQL stays in the repositories and that
services and repositories do not use FastAPI.

### 2.2 Main design decisions

| Decision | Reason |
| --- | --- |
| Rules are checked in the service **and** as database constraints | The service gives a clear message. The constraint still holds if a check is missed or two requests race |
| Plain SQL, no ORM | Accepting a bid depends on exact row locks, which are easier to see and test in SQL |
| Notifications are written in the same transaction as the change | A change that is rolled back leaves no false notification (REQ-NTF-6) |
| The client asks for the unread count every 30 seconds | Simpler than a live connection, and it works on a server that sleeps when idle |
| One account can both hire and work | Many workers also need other trades. This revises BR-1; see section 9 |

## 3. Data design

### 3.1 Entities

```mermaid
erDiagram
  cities ||--o{ users : "home of"
  cities ||--o{ jobs : "in"
  users ||--o| worker_profiles : "worker mode"
  worker_profiles ||--o{ worker_skills : offers
  service_categories ||--o{ worker_skills : "trade"
  service_categories ||--o{ jobs : "trade"
  users ||--o{ jobs : posts
  worker_profiles |o--o{ jobs : "asked directly"
  jobs ||--o{ bids : receives
  worker_profiles ||--o{ bids : sends
  jobs ||--o| bookings : becomes
  bids ||--o| bookings : "accepted as"
  bookings ||--o| reviews : "reviewed in"
  worker_profiles ||--o{ saved_jobs : keeps
  jobs ||--o{ saved_jobs : "kept in"
  users ||--o{ notifications : receives
  users ||--o{ support_tickets : sends
```

| Table | Holds | Worth knowing |
| --- | --- | --- |
| `users` | Name, e-mail, phone, password hash, home city | E-mail is unique whatever its capitals. Phones are stored as `+923XXXXXXXXX` |
| `worker_profiles` | Bio, experience, availability, rating | One row per account with worker mode on |
| `worker_skills` | Trade and hourly rate | One row per trade; rate from Rs 1 to 100,000 |
| `jobs` | What is needed, area, address, budget, status | `PUBLIC` jobs go to matching workers; `DIRECT` jobs go to one worker |
| `bids` | Price, flat or hourly, arrival time, note, status | One bid per worker per job |
| `bookings` | Agreed price, status, times, who cancelled and why | One booking per job |
| `reviews` | 1 to 5 stars, comment | One review per booking |
| `notifications` | Type, message, what it refers to, read or not | |
| `saved_jobs` | Jobs a worker keeps for later | |
| `support_tickets` | Requests to the team, and the reply | Answered in the Supabase dashboard |
| `cities`, `service_categories` | 6 cities and 6 trades | Adding one needs only a new seed row (NFR-ADP-1) |

Money is a whole number of rupees. Times are stored with their time zone, sent as UTC and shown in
Pakistan time.

### 3.2 Business rules and where they are enforced

| Rule | In short | Database guard |
| --- | --- | --- |
| BR-1 (revised) | Nobody deals with themselves: no bid on your own job, no direct request, booking or review to yourself | `no_self_bid`, `no_self_direct`, `no_self_booking`, `no_self_review` |
| BR-3 | A worker bids only on public jobs in their city and trades, or on requests sent to them | Service only |
| BR-4 (revised) | One bid per worker per job. Its price can go down, only when the customer asks, at most 3 times | `one_bid_per_worker`, and the checks on `bid_price_requests` |
| BR-5 | Only the customer sees the bids on a job | Service only |
| BR-6, BR-7 | Only a pending bid on an open job can be accepted, once | `one_booking_per_job`, `one_booking_per_bid` |
| BR-8 (revised) | Only the six allowed booking changes; the worker marks the work done and the customer confirms it | `started_recorded`, `done_recorded`, `completed_recorded`, `cancel_recorded` check the dates and reasons |
| BR-9 | One review, only for a completed booking | `one_review_per_booking` |
| BR-10 | Phone numbers and the street address stay hidden until there is a booking | Service only; the search view has no phone column |
| BR-12 | A direct request needs a worker with that trade, in that city, who is not offline | Service only |
| BR-13 | The rating is the average of all reviews, shown to one decimal | Recalculated in the same transaction as the review |
| BR-14 | The customer is told that workers are not checked or insured | Client: a notice before the first booking |
| BR-15 | Repeated wrong passwords cause a wait, never a locked account | API memory |

### 3.3 Indexes

`002_indexes.sql` adds an index for each list a user opens often: the job feed, direct requests, my
jobs, my bids, bookings, reviews, worker search and unread notifications (NFR-PERF-7). Two are
partial, so they stay small: the feed index covers only open public jobs, and the unread index only
unread notifications.

## 4. API design

All paths start with `/api`. The full description of every request and response is in
[openapi.json](openapi.json), and at `/docs` on a running server (NFR-MNT-3).

### 4.1 Conventions

- **Sign-in:** `Authorization: Bearer <token>` on everything except health, cities, register and login.
- **Lists:** `?page=1&size=10`, at most 20 items. The reply is `{items, page, size, has_more}`.
- **Errors:** `{code, message, fields?}`. The message is plain language for the user. `fields` ties a
  problem to a form field.

| Status | Means |
| --- | --- |
| 401 | Not signed in, or the session has ended |
| 403 | Signed in, but not allowed |
| 404 | Not there, or not yours to see; the two look the same, so ids reveal nothing |
| 409 | The situation has changed, for example the job has closed |
| 422 | The input breaks a rule |
| 429 | Too many wrong passwords; `Retry-After` says how long to wait |
| 500 | Our fault; no technical detail is shown (NFR-SEC-8) |

### 4.2 Endpoints

| Feature | Endpoint | Who |
| --- | --- | --- |
| Health | `GET /health` | Anyone |
| F1 Accounts | `POST /auth/register`, `POST /auth/login`, `GET /cities` | Anyone |
| | `GET /auth/me`, `PATCH /auth/me` (change city) | Signed in |
| F2 Profiles | `POST /workers/me` (turn on worker mode), `GET /workers/{id}` | Signed in |
| | `GET /workers/me`, `PUT /workers/me`, `PUT /workers/me/skills` | Worker |
| F3 Catalog | `GET /categories` | Signed in |
| F4 Jobs | `POST /jobs`, `GET /jobs/mine`, `GET /jobs/{id}` | Signed in |
| | `POST /jobs/{id}/cancel` | Customer of the job |
| | `GET /jobs/feed` | Worker |
| | `POST /jobs/{id}/decline` | The worker who was asked |
| F5 Bids | `POST /jobs/{id}/bids`, `GET /bids/mine` | Worker |
| | `GET /jobs/{id}/bids` | Customer of the job |
| F6 Accept | `POST /bids/{id}/accept` | Customer of the job |
| F7 Bookings | `GET /bookings`, `GET /bookings/{id}`, `PATCH /bookings/{id}/status` | The two sides |
| F8 Reviews | `POST /bookings/{id}/review` | Customer of the booking |
| F9 Search | `GET /workers` | Signed in |
| F10 Notifications | `GET /notifications`, `GET /notifications/unread-count`, `POST /notifications/{id}/read`, `POST /notifications/read-all` | Signed in, own only |
| F11 Saved jobs | `GET /saved-jobs`, `PUT /saved-jobs/{id}`, `DELETE /saved-jobs/{id}` | Worker |
| Support | `POST /support/tickets`, `GET /support/tickets`, `GET /support/tickets/{id}` | Signed in, own only |

## 5. Key behaviour

### 5.1 Accepting a bid

This is the one step where a race could do real harm: two accepts at the same moment must never
create two bookings (REQ-BOOK-4).

```mermaid
sequenceDiagram
  participant C as Customer
  participant A as API
  participant D as Database
  C->>A: Accept bid
  A->>D: Begin, lock the job row
  Note over A,D: A second accept waits here
  A->>D: Read the bid
  alt Job is open and bid is pending
    A->>D: Create the booking, accept this bid, reject the rest
    A->>D: Job in progress, notify every bidder
    A->>D: Commit
    A-->>C: 201 booking, with the worker's phone number
  else Too late
    A->>D: Roll back
    A-->>C: 409 job no longer open
  end
```

A test sends 20 accepts at once and checks that exactly one booking exists. If the lock ever failed,
the `one_booking_per_job` constraint would still stop the second booking.

### 5.2 Booking lifecycle

```mermaid
stateDiagram-v2
  [*] --> SCHEDULED: customer accepts a bid
  SCHEDULED --> IN_PROGRESS: worker starts
  IN_PROGRESS --> AWAITING_CONFIRMATION: worker marks it done
  AWAITING_CONFIRMATION --> COMPLETED: customer confirms, or 48 hours pass
  AWAITING_CONFIRMATION --> IN_PROGRESS: customer says it is not finished, with a reason
  SCHEDULED --> CANCELLED: either side, with a reason
  IN_PROGRESS --> CANCELLED: either side, with a reason
  COMPLETED --> [*]
  CANCELLED --> [*]
```

The six allowed changes are listed in one table in the code, and nowhere else. When a booking is
completed or cancelled, its job gets the same status.

The worker cannot complete a booking alone. If the customer does not answer within 48 hours, the
booking completes by itself, so a silent customer cannot hold it open; they can still leave a review.
The running API looks for such bookings at startup and every five minutes (`app/sweeper.py`), so on a
server that sleeps when idle this happens when it next wakes. If the two sides cannot agree, either
can report a problem from the booking, and the team settles it with `scripts/settle_booking.py`.

### 5.3 Jobs and bids

| Event | Job | Bids on it | Who is notified |
| --- | --- | --- | --- |
| Job posted | Open | | The worker, for a direct request |
| Bid sent | | Pending | The customer |
| Customer asks for a lower price | | Still pending, same price | The worker |
| Worker agrees, names a price in between, or keeps theirs | | Still pending, at the price that follows | The customer |
| Customer declines a bid | Still open | That one rejected, for good | That worker |
| Bid accepted | In progress | One accepted, the rest rejected | Every bidder |
| Customer cancels the job | Cancelled | Rejected | Every bidder, and the worker who was asked |
| Worker declines a direct request | Cancelled, with a note | Rejected | The customer |

The customer can accept a bid while the worker is still deciding on a lower price. Both changes take
the same lock on the job, and a price never rises, so the customer never books at more than they saw.

Open jobs never expire (TBD-1). The feed shows how long ago each was posted.

### 5.4 Changing city

Workers get jobs only in their home city. When a worker moves, their pending bids in the old city are
withdrawn and direct requests there are declined, and each customer is told. A scheduled or running
booking in another city blocks the move.

### 5.5 Deleting an account

Accounts are deleted on request, by the team, with `backend/scripts/delete_account.py` (TBD-6). The
person is removed and the history stays:

- **Removed:** name, e-mail, phone, password, bio, trades, street addresses, saved jobs, notifications
  and support requests.
- **Kept, as "Deleted user":** bookings, bids, reviews and job descriptions. Other people's records
  and ratings do not change.
- **Blocked** while a booking is scheduled or in progress. Open jobs and bids are closed, and the
  other side is told.

Free text is not searched for personal details. A weekly backup may hold the old data until it
expires, 7 days later.

## 6. Security

| Threat | Protection |
| --- | --- |
| Stolen database | Passwords are stored only as Argon2id hashes (NFR-SEC-1) |
| Guessing passwords | Five failures in 10 minutes cause a 60-second wait (NFR-SEC-9) |
| Finding out who has an account | A wrong password and an unknown e-mail at login get the same answer in the same time (REQ-AUTH-7). Registration does say when an e-mail is taken |
| Forged session | Tokens are signed (HS256) and last 24 hours (NFR-SEC-2) |
| Reading other people's data | Every record is checked against the caller; phones and addresses follow BR-10 (NFR-SEC-3) |
| SQL injection | Every value is a bound parameter; sort orders come from a fixed list (NFR-SEC-4) |
| Script injection | User text is shown only as text; a lint rule bans raw HTML (NFR-SAF-5) |
| Going around the API | Row-level security is on with no policies, so Supabase's own data API returns nothing |
| Plain HTTP | Redirected to HTTPS in production (REQ-COM-1) |
| Other websites calling the API | Only the configured origins are allowed (REQ-COM-3) |

Known limits:

- A token cannot be withdrawn before it expires. After an account is deleted, its old token can no
  longer load the account, post a job, change a profile or contact support.
- The failed-login count is kept in memory, so a restart clears it. This is acceptable while there is
  one API server.

## 7. User interface

The client is designed for a 360 px phone first; a desktop shows the same parts in a wider layout
(REQ-UI-1).

| Hiring | Working |
| --- | --- |
| ![Two bids on a job, with prices and arrival times](images/customer-bids.png) | ![The bid form in English and Roman Urdu](images/worker-bid.png) |

- **Two sides, one account.** Accounts with worker mode have a Hire / Work switch. It only changes
  which screens are shown.
- **Navigation.** A bottom tab bar on phones: My jobs, Post job, Find workers and Bookings when
  hiring; Find work, My bids, Saved, Bookings and Profile when working. Notifications and the account
  are at the top.
- **Two languages.** Worker screens show English and Roman Urdu together (NFR-USE-1), and trades
  always have an icon and both names. All the wording is in `frontend/src/i18n/labels.ts`. Some
  server error messages are in English only.
- **Readable and tappable.** Body text is 16 px, buttons and tabs are at least 44 px, and contrast
  meets WCAG AA (REQ-UI-3, REQ-UI-4). Tests check this on every screen.
- **Safe actions.** Accepting a bid, cancelling and declining each ask first (REQ-UI-7).
- **When things go wrong.** A refused form keeps what was typed and marks the field. A failed page
  offers a retry. A request over 3 seconds shows "Waking up the server", because the free server
  sleeps when idle (NFR-PERF-3).

| Screen | Address |
| --- | --- |
| Log in, register | `/login`, `/register` |
| My jobs, post a job, one job | `/jobs`, `/jobs/new`, `/jobs/:id` |
| Find workers, one worker | `/workers`, `/workers/:id` |
| Bookings, one booking with its review | `/bookings`, `/bookings/:id` |
| Find work, my bids, saved jobs, profile | `/feed`, `/bids`, `/saved`, `/profile` |
| Notifications, account | `/notifications`, `/account` |
| Help, new request, one request | `/help`, `/help/new`, `/help/requests/:id` |

## 8. Deployment

This is the plan; it has not been carried out yet.

| Part | Where | Setup |
| --- | --- | --- |
| Client | Vercel, from `frontend/` | `vercel.json` sends every address to the app. `VITE_API_URL` points at the API |
| API | Render, from `backend/`, one server | Health check at `/api/health`. Settings are listed in `backend/.env.example` |
| Database | Supabase, in the region nearest Pakistan | Session pooler address, with TLS required (REQ-COM-7) |

- **Migrations** are numbered SQL files that only add to the schema, so the running API keeps working
  while a new version starts.
- **Backups** run weekly and are kept for 7 days (TBD-7).
- **Fallback for a demo:** `docker compose up` runs the database and API on a laptop.

Targets: 95% of requests under 200 ms with 50 users (NFR-PERF-1, NFR-PERF-5). Results are in
[test-report.md](test-report.md).

## 9. Decisions that complete or change the SRS

### 9.1 Open points (TBD), now closed

| TBD | Decision |
| --- | --- |
| 1 Job expiry | None in version 1.0 |
| 2 Password hashing | Argon2id with 19,456 KiB of memory, 2 passes, 1 thread; to be measured on Render |
| 3 Notification refresh | Every 30 seconds, paused while the tab is hidden |
| 4 Arrival times | 30 minutes, 1, 2, 4 or 8 hours, or 1 day |
| 5 Trades and cities | Electrician, Plumber, Carpenter, AC Repair, Painter, Appliance Repair; Islamabad, Rawalpindi, Lahore, Karachi, Peshawar, Swabi |
| 6 Account deletion | The account is made anonymous; see section 5.5 |
| 7 Backups | Weekly |
| 8 Session length | 24 hours, with no refresh token |
| 9 Load target | 50 users, measured with Locust |

### 9.2 Changes to the SRS

These need to go into SRS revision 1.1.

- **BR-1** fixed one role at sign-up. Now every account can hire, and worker mode can be turned on at
  any time.
- **BR-4** fixed a bid's price once sent. Now the customer can decline a bid, or ask for a lower
  price. This adds the table `bid_price_requests`.
- **BR-8** let the worker complete a booking alone. Now the customer confirms the work or sends it
  back, and it completes by itself after 48 hours. This adds the status `AWAITING_CONFIRMATION` and
  the columns `bookings.done_at` and `bookings.not_done_reason`.
- **Fig. 8 (data model)** lacks `jobs.cancel_note` (REQ-JOB-5) and `bookings.cancelled_at`
  (REQ-LIFE-7). Both were added, and so were `users.deleted_at` and the `support_tickets` table.
- **Table 6 (endpoints)** lacks `GET /jobs/{id}` and `GET /auth/me`, which the screens need. Changing
  city, turning on worker mode and the support requests were also added.
- **Fig. 12 (registration)** sends a new user to the login screen. Registering now signs them in.
- **REQ-AUTH-3** does not say how phone numbers are stored. They are stored as `+923XXXXXXXXX`.
- **Declining a direct request** also rejects any bid the worker had already sent on it.
- **Table numbering** skips Table 9.

### 9.3 Where the build differs from the implementation guide

- The client uses its own small data hooks and form checks, not TanStack Query, React Hook Form and Zod.
- The last two arrival times read "8 hours" and "1 day", not "Same day" and "Next day".
- Addresses do not start with `/c` or `/w`, because one account can use both sides.

## 10. Testing

Tests carry the identifier they prove, so [traceability.md](traceability.md) can be generated from
the results. The approach and figures are in [test-report.md](test-report.md).

## To be completed by the team

- **BR-2 and BR-11** are not described here. The guide this document was written from does not
  explain them, so check them against the SRS.
- Approval names and date, if the course requires them.
