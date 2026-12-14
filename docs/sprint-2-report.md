# Sprint 2 report (D6, draft): F6 to F11

**All six features are built, backend and client, and their tests pass.** Nothing is deployed, so
the sprint gate, a demo on the production URL, has not been met.

The plan put this sprint in weeks 5 and 6. F6 to F8 were committed on 5 December 2026, and F9 to F11
and the client on 7 December, in week 1.

## Delivered

| Feature | What a user can do |
| --- | --- |
| F6 Accept a bid | Book one worker; the other bids are declined at the same moment |
| F7 Bookings | Start, complete or cancel a booking, and see the other person's phone number |
| F8 Reviews | Rate a completed booking once; the worker's average updates straight away |
| F9 Find workers | Filter by trade, city, rating and availability; sort by rating or rate |
| F10 Notifications | See what changed, with an unread count that refreshes every 30 seconds |
| F11 Saved jobs | Keep jobs for later; closed ones stay listed and are marked |

## The main risk: double booking

Accepting a bid was the one feature with real technical risk. Two accepts at the same moment must
never create two bookings. The job is locked while a bid is accepted, and the database allows only
one booking per job. A test sends 20 accepts at once and checks that exactly one succeeds.

## Added beyond the plan

- **Help & support** (14 December): common questions, and requests to the team. The team answers in
  the Supabase dashboard, and the user is notified.

## Finished after the features

Added on 14 December 2026: the safety notice before a first booking (NFR-SAF-3), the demo data,
Roman Urdu labels on the worker screens, account deletion on request (TBD-6), and the end-to-end and
client unit tests.

## Carried over

- Deployment, and the workflows for migrations, keep-alive and backups
- The Roman Urdu review with at least 3 workers

## Evidence

See [test-report.md](test-report.md) and [traceability.md](traceability.md).

## To be added by the team

- Demo date, who attended and their feedback
- What went well and what to change
