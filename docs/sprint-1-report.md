# Sprint 1 report (D5, draft): F1 to F5

**All five features are built, backend and client, and their tests pass.** Nothing is deployed, so
the sprint gate, a demo on the production URL, has not been met.

The plan put this sprint in weeks 3 and 4. The backend was committed on 5 December 2026 and the
client on 7 December, in week 1.

## Delivered

| Feature | What a user can do |
| --- | --- |
| F1 Accounts | Register, log in, stay signed in for 24 hours; five wrong passwords cause a 60-second wait |
| F2 Worker profiles | Set trades, hourly rates, experience, bio and availability |
| F3 Catalog | Choose from 6 cities and 6 trades |
| F4 Jobs | Post a public job or a direct request, cancel it, or decline a request |
| F5 Bids | See matching jobs, send one bid per job, and compare the bids on a job |

## Changes from the plan

- **One account can hire and work.** The SRS fixed one role at sign-up (BR-1). Now every account can
  hire, and worker mode can be turned on at any time. Nobody can bid on, book or review themselves.
- **Registering signs the user in.** The SRS diagram (Fig. 12) sends them to the login screen.
- **The backend was finished before the client was started.** The guide asked for each feature to be
  built end to end.
- **Changing city was added.** A worker's open bids in the old city are withdrawn.

## Evidence

The named tests for BR-3, BR-4 and BR-5 pass. See [test-report.md](test-report.md) and
[traceability.md](traceability.md).

## Carried over

- Deployment to Supabase, Render and Vercel

Roman Urdu labels on worker screens were also carried over. They were added on 14 December 2026 and
still need a review with workers.

## To be added by the team

- Demo date, who attended and their feedback
- What went well and what to change
