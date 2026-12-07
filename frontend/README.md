# Karigar frontend

React 19 + TypeScript + Vite + Tailwind CSS v4 + React Router 7. Talks to the FastAPI backend in `../backend`.

## Run it

```bash
npm install
npm run dev        # http://localhost:5173
```

Start the backend first (`cd ../backend && uv run python -m app`, port 8000). In development Vite
proxies `/api` to it, so no CORS setup is needed. For a production build set `VITE_API_URL` to the
backend's origin (see `.env.example`) and make sure that origin's `CORS_ORIGINS` includes the
frontend's URL.

```bash
npm run lint       # oxlint
npm run build      # type-check + production build into dist/
```

## Layout

```
src/lib/api.ts          fetch wrapper and every endpoint; ApiError carries {status, code, message, fields, retryAfter}
src/lib/types.ts        types mirroring backend/app/schemas
src/lib/validation.ts   client checks that mirror the backend's field rules
src/lib/format.ts       money, arrival times, dates, status labels
src/lib/hooks.ts        useResource (one thing) and usePaged (a list with "Show more")
src/lib/catalog.ts      useCategories: fetched once per session
src/auth/               AuthProvider (session, Hire/Work side, worker mode), useAuth, route guards
src/components/         AppShell (header, phone tab bar), ui, form, Modal, Toast, JobCard, AuthLayout
src/pages/              one file per screen (see the routes in App.tsx)
src/index.css           design tokens (@theme)
```

## Screens

| Route | Who | Screen |
| --- | --- | --- |
| `/jobs`, `/jobs/new`, `/jobs/:id` | anyone | My jobs; post a job or a direct request (`?worker=`); job detail with bids, accept, cancel, or a bid form and decline for workers |
| `/workers/:id` | anyone | A worker's public profile, with "Send a request" |
| `/bookings`, `/bookings/:id` | anyone | Bookings for the current side; start, complete, cancel (with a reason), review |
| `/account` | anyone | City, worker mode, log out |
| `/feed`, `/bids`, `/profile` | worker mode | Job feed, my bids, own profile (availability, trades and rates, bio) |

`/` goes to the current side's home: `/jobs` when hiring, `/feed` when working.

## Errors

- Field errors from the server (`fields`) show under their inputs; `_` and anything without a
  field show in a `FormAlert` at the top of the form.
- A failed page load shows `ErrorState` with "Try again", or "Go home" for a 404.
- Errors from actions in a modal show inside the modal. A 409 (someone else changed it first)
  also reloads the page so the user sees the current state.
- Actions with nowhere else to report go to a toast.

## Design system

All tokens live in `src/index.css` (`@theme`). Use the semantic names, never raw hex values.

- **Direction:** a familiar job-board layout. White cards on a light grey `page`, near-black text,
  and one brand indigo (`accent`) for every action, link, selection and focus.
- **Readability:** body text is 16 px (`text-base`, `text-control`), secondary text 15 px
  (`text-sm`), and nothing is smaller than 14 px (`text-caption`). `fg`, `fg-2` and `fg-3` all pass
  WCAG AA on white and on `page`.
- **Status tags** (`Badge`): `wait` teal-blue (`info`), `active` amber (`warning`), `done` green,
  `off` grey. Labels come from `lib/format.ts`.
- **Shared pieces** (`components/ui.tsx`):
  - Buttons are pills: primary solid indigo, secondary indigo outline, ghost indigo text.
  - Lists are one card with ruled rows (`RowList`, `Row`, `RowTitle`); the title turns indigo and
    underlines on hover.
  - Status views use underline `Tabs`; trade filters and sort orders use pill `Chips`.
  - Detail pages use `DetailLayout`: the content and a sticky sidebar holding the price and
    actions. On a phone the sidebar comes first.
  - People get an initials `Avatar` with a tint from their name and an availability dot.
    Ratings use gold stars (`star`).
- **Sign-in screens:** a deep indigo `panel` with the steel `TapeMeasure` (tape colours belong to
  it only) and the `TickRule` divider.
- **Type:** Archivo, 400 to 700. Titles are semibold. Text is sentence case, with no uppercase
  tracked labels.
- **Copy:** buttons name the action ("Accept bid", "Send request"); modals have a title and at
  most one short line; empty states say what to do next.
- **Phones first:** a bottom tab bar, full-width actions, 44 px or larger touch targets, and modals
  as bottom sheets.

## Session rules (from the backend)

- `register` and `login` both return a 24-hour token; there is no refresh token. The session is
  dropped when it expires or when any request gets 401.
- Logout is client-side only.
- A 429 on login carries `Retry-After`; the login button counts it down.
