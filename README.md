# BriefToDemo: Multi-Agent Solution Demo Builder

Conjure is a B2B sales tool with two connected surfaces:

1. **Client Demo Builder** (public, no login) — a prospect describes a business problem in plain English, watches a real 5-agent Gemini pipeline build a solution live, reviews/edits the generated workflow, and explores an auto-running interactive preview of the agent working — before ever talking to a salesperson.
2. **Admin Console** (internal, login-gated) — the sales team's view of every prospect who's used the tool: activity trends, approval rate, trials used, premium conversion, and a full per-client history of what they tried and approved.

The frontend (this directory) is now wired to a real backend — see `backend/` (FastAPI + a live Gemini agent pipeline). Data persistence is still a placeholder: the backend's `db/memory_store.py` holds everything in process memory, so it resets whenever the backend restarts. See [Known limitations](#known-limitations) below.

---

## Tech stack

- **Next.js** (App Router, `/app` directory), latest stable, Turbopack
- **JavaScript** (`.jsx`), not TypeScript
- **Plain CSS** with custom properties (`app/globals.css`) — no Tailwind. Two class namespaces, `ent-*` (client app) and `adm-*` (admin console), share one set of theme tokens so light/dark mode stay visually consistent across both surfaces.
- **lucide-react** for icons
- **Inter** + **JetBrains Mono** fonts, loaded via `next/font/google`
- **FastAPI backend** (`backend/`, separate README there) — real Gemini-powered agent pipeline, JWT-authenticated admin API

---

## Project structure

```
app/
  layout.js              Root layout — fonts, <html> theme class scaffolding, metadata
  page.js                 "/" → renders <ClientDemoFlow/>
  globals.css             Merged design system for both apps (light + dark tokens)
  admin/
    page.js               "/admin" → renders <AdminConsole/> (gated by proxy.js)
  login/
    page.js               "/login" → admin sign-in form (chains into the backend's own login too)
  api/auth/
    login/route.js        POST — validates page-gate credentials, sets httpOnly session cookie
    logout/route.js       POST — clears the session cookie
    me/route.js           GET  — returns the current page-gate session (or {authenticated:false})
components/
  ClientDemoFlow.jsx      The full client-facing demo builder (all 8 screens)
  AdminConsole.jsx        The admin dashboard + clients directory + client modal
lib/
  storage.js              Swappable key-value persistence (localStorage) — theme preference only now
  api.js                  Client for the FastAPI backend (leads/attempts/modules/admin endpoints)
  adminSession.js          sessionStorage helpers for the backend JWT (separate from the page-gate cookie)
  auth.js                  Swappable mock credential check + session encode/decode (page-gate only)
proxy.js                  Route gate for /admin (Next.js 16's "middleware" convention)
backend/                  FastAPI backend — see backend/README.md
```

---

## Running it

You need **both** the backend and the frontend running.

**Backend** (see `backend/README.md` for full detail):
```bash
cd backend
python -m venv .venv && . .venv/Scripts/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env      # fill in GEMINI_API_KEY at minimum
uvicorn app.main:app --reload --port 8000
```

**Frontend** (this directory):
```bash
cp .env.local.example .env.local   # NEXT_PUBLIC_API_URL, defaults to http://localhost:8000
npm install
npm run dev      # http://localhost:3000
```

or, against a production build: `npm run build && npm run start`.

- Client app: **http://localhost:3000/**
- Admin console: **http://localhost:3000/admin** (redirects to `/login` if not signed in)
- Mock admin credential (placeholder, swap before shipping): `admin@conjure.dev` / `conjure-admin` — defined identically in both `lib/auth.js` (page-gate) and the backend's `lib/auth.js` equivalent (seeded on backend startup), so one login screen authenticates both layers.

---

## Navigation map

```
                     ┌─────────────────────────────┐
                     │   CLIENT DEMO BUILDER  ( / ) │
                     └─────────────────────────────┘
   Home ──"Build it live"──▶ Email ──▶ Requirement ──▶ Building ──▶ Demo Dashboard
    ▲                                     ▲                              │
    │                                     │ (Not quite — try again,      │
    │                                     │  up to 3 total trials)       ├─▶ Approve ──▶ Approved screen
    │                                     └──────────────────────────────┤
    │                                                                    ├─▶ Reject on 3rd try ──▶ Exhausted screen
    │                                                                    │
    │                                                    "Play module" ──┴─▶ Module Demo (own page, "← Back to demo" returns)
    │
    └── footer "Admin" link (small, low-contrast) ──▶ /login ──▶ /admin
```

```
                ┌───────────────────────────────┐
                │      ADMIN CONSOLE  (/admin)   │  ← gated by proxy.js
                └───────────────────────────────┘
  /admin (no session) ──proxy.js redirect──▶ /login?redirect=/admin
  /login ──sign in──▶ Next.js page-gate cookie + backend JWT (sessionStorage) ──▶ /admin
       │
       ├── top nav pill: "Dashboard" (stat cards, chart, recent activity — from GET /admin/stats)
       ├── top nav pill: "Clients" (search + grid ──click──▶ async fetch ──▶ client detail modal)
       └── "Admin ▾" chip (top right) ──▶ dropdown:
              ├── "Back to client site" → "/"  (both sessions stay valid)
              └── "Logout" → clears both sessions → "/"
```

### Client Demo Builder — screen by screen

1. **Home** (`view: "home"`) — marketing page. Header nav ("Why it works", "How it works") smooth-scrolls to sections on the same page. "Build it live" (header and hero) starts the flow. No login required.
2. **Email** (`view: "email"`) — single email field, validated on submit, then `POST /leads` registers it with the backend (a non-fatal call — a network hiccup here doesn't block the flow, since `POST /attempts` will register the email anyway). If the backend reports the email has no trials left (`canAttempt: false`), skips straight to the Exhausted screen.
3. **Requirement** (`view: "requirement"`) — textarea for the problem description, an optional file-attach link (chip + remove button once attached), and example chips that pre-fill the textarea. First visit shows a two-dot progress indicator and a "Back" link to Email; a retry (after rejecting a demo) shows a "Trial X of 3" banner instead and skips straight past Email. "Build it" is disabled only when there's neither text nor an attached file.
4. **Building** (`view: "building"`) — a live 4-agent pipeline animation (Requirement → Planner → Critic → Executor) plays while `POST /attempts` runs for real in the background — a `multipart/form-data` call carrying the email, requirement text, and the raw attached file (if any) to the backend, which runs its own 5-agent Gemini pipeline server-side and returns the generated spec. A failed call surfaces an inline error on the Requirement screen (a 403 routes straight to Exhausted; a 429 shows a "try again shortly" message) — there's no more silent client-side fallback spec now that a real backend exists.
5. **Demo Dashboard** (`view: "demo"`) — the core screen, in two phases:
   - **Before confirmation**: the left "Modules" panel lists the AI-generated functional modules; clicking one opens a per-requirement editor in the center panel (edit/remove/add requirement lines, Previous/Next nav) — purely local state, no network call per keystroke. Once every module has been visited, a "Yes, generate modules" confirm block appears; confirming syncs each module's final requirement list to the backend via `PUT /modules/{id}/requirements` before revealing the live preview.
   - **After confirmation**: the whole item set auto-processes — no manual Run button. The center panel becomes a "Live Preview": a row of clickable item pills (each with a pending/spinning/done indicator) plus a detail panel showing the selected item's input, an animated "Analyzing…" reasoning typewriter, then the categorized result and a routing confirmation banner. The right "Outcomes" panel fills in with categorized items and confidence bars as processing completes. Each module card also gets a "Play module" button.
   - Below: a "Solution Quality" gauge (0–10, computed server-side by the backend's Evaluator agent) and the decision bar — **"Approve this demo"** (`POST /attempts/{id}/approve`) or **"Not quite — try again"** (`POST /attempts/{id}/reject`, labeled "This isn't it" on the last trial; the backend's `trialsExhausted` flag decides whether this routes to a retry or the Exhausted screen).
6. **Module Demo** (`view: "module-demo"`) — opened via "Play module"; the same Live Preview pattern scoped to just that module's items, auto-running on open. "← Back to demo" returns to the still-fully-visible module list.
7. **Approved** (`view: "approved"`) — confirmation screen; "Return home" goes back to Home.
8. **Exhausted** (`view: "exhausted"`) — shown after the 3rd unapproved attempt (or a `canAttempt`/`trialsExhausted` check from the backend); same "Return home" exit.

**Cross-navigation to admin**: the Home footer has a small, low-contrast "Admin" link (styled to match the faint footer text, not meant to draw a client's eye) that routes to `/admin`.

### Admin Console — screen by screen

- **Header**: Conjure logo (left), centered "Dashboard"/"Clients" nav pills, an "Admin ▾" chip and theme toggle (right). The chip shows the signed-in admin's email (from the page-gate session, `/api/auth/me`) and opens a dropdown on click with:
  - **"Back to client site"** — plain navigation to `/`, both sessions stay valid.
  - **"Logout"** — clears the page-gate cookie and the backend JWT, then redirects to `/`.
- **Dashboard tab**: 6 stat cards (tries in last 7/30/90 days; approved %; avg. trials per client; premium % — a deterministic illustrative flag, no real subscription system yet), a horizontal bar chart of daily submissions over 14 days, and a "Recent activity" feed — all fetched live from `GET /admin/stats`.
- **Clients tab**: search-by-email + count pill, a card grid of every client who approved at least one demo (avatar, email, approved agent name, premium tag) — fetched from `GET /admin/clients?q=...` (debounced on typing). Clicking a card fetches the full detail from `GET /admin/clients/{id}` (a small loading spinner shows while that's in flight) and opens a modal with first-seen/last-active dates, trial count, and every attempt as its own card.
- If the backend reports zero total leads, a small note appears instead of a data table ("No client activity yet…") — the backend's in-memory store is empty until someone actually runs the client flow.

### Auth flow

There are **two independent auth layers** here, chained together at `/login` but otherwise unrelated:

1. **Page gate** — `proxy.js` (Next.js 16's renamed `middleware.js` convention) checks for a `conjure_session` cookie on every request to `/admin` and its subpaths. No/invalid session → redirect to `/login?redirect=/admin`. This layer controls whether a browser can load the `/admin` route at all; see `lib/auth.js` and `app/api/auth/*` for the mock credential check and httpOnly cookie handling (unchanged from before backend integration).
2. **Backend data access** — a JWT from the FastAPI backend's `POST /admin/login`, required to actually call `/admin/stats`, `/admin/clients`, etc. `app/login/page.js` requests this automatically right after the page-gate login succeeds (same email/password, since the mock credentials match on both sides by design) and stores it in `sessionStorage` via `lib/adminSession.js` — **not** an httpOnly cookie, since `AdminConsole.jsx` needs to read it client-side to attach `Authorization: Bearer <token>` on its direct browser-to-backend fetches. If this token is missing or the backend rejects it (401), `AdminConsole` redirects back to `/login` to get a fresh one.

---

## Known limitations

- **No real database, on either side**: the backend's `db/memory_store.py` holds everything in process memory — restarting the backend (`uvicorn`) wipes every lead, attempt, and admin account except the one seeded at startup. This is an intentional, documented placeholder (see `backend/README.md`) with a clean swap point (`db/repository.py`), not a bug.
- **Mock auth, on both sides**: one hardcoded admin credential (`admin@conjure.dev` / `conjure-admin`), duplicated in the frontend's `lib/auth.js` and the backend's equivalent so one login screen satisfies both auth layers. Don't ship this to a public repo or production deploy as-is.
- **Two frontend origins, two servers**: the client flow calls the backend directly from the browser (`NEXT_PUBLIC_API_URL`, CORS-allowed); nothing works if the backend isn't running alongside the frontend. There's no more offline/fallback demo mode — a backend outage now surfaces as a visible error on the Requirement screen rather than a silently-faked spec, which is deliberate for this integration pass (easier to tell real wiring bugs from cosmetic ones) but is a UX regression from the earlier standalone-frontend build.
- **Gemini free-tier limits apply**: the backend's rate limiter and retry/backoff exist specifically because of this — see `backend/README.md` for the current model, limits, and known upstream model-availability issues encountered during testing.
