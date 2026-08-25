# Conjure Backend

FastAPI backend for the Conjure demo generator. See the repo root
[README.md](../README.md) for what the product does end to end; this file
covers just the backend.

## Status: UI-first backend, real DB deferred

Per the current build plan, the database layer is intentionally **stubbed**:

- `app/db/repository.py` defines the full data-access contract every router
  and the agent pipeline depend on.
- `app/db/memory_store.py` backs that contract with plain in-process dicts —
  **everything resets when the server restarts.**
- `app/models/*.py` are plain dataclasses, not SQLAlchemy ORM classes, with
  field names already aligned to the target schema so the eventual swap is
  mechanical, not a redesign.
- `app/db/session.py`, `app/db/base.py`, and `alembic/` are wired up and
  ready to go the moment real SQLAlchemy models land — but there is nothing
  to migrate yet. Do not run `alembic revision --autogenerate` expecting
  output; it'll be empty until `app/models/` are rewritten as real ORM
  classes inheriting from `db.base.Base`.

**When the real schema lands:** rewrite `app/models/*.py` as SQLAlchemy
models, then reimplement each function in `app/db/repository.py` against an
`AsyncSession` from `app/db/session.py::get_session()`. No router, service,
or agent code needs to change — they only ever call into `repository.py`.

## Running locally

```bash
cd backend
python -m venv .venv
. .venv/Scripts/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env            # then fill in GEMINI_API_KEY at minimum
uvicorn app.main:app --reload --port 8000
```

- API root: **http://localhost:8000**
- Interactive docs: **http://localhost:8000/docs**
- Health check: **http://localhost:8000/health**

A mock admin account (`admin@conjure.dev` / `conjure-admin` — same
credential the frontend's `lib/auth.js` placeholder used) is seeded
automatically on startup so `POST /admin/login` works without any setup.
**Do not ship this seed to production** — remove it once real admin
provisioning exists.

CORS is open to `http://localhost:3000` (the Next.js dev server) by default;
change `CORS_ORIGINS` in `.env` (comma-separated) if that changes.

## Migrations (not yet applicable)

`alembic.ini` and `alembic/env.py` are scaffolded and read `DATABASE_URL`
from `Settings`, but `app/db/base.py`'s `Base.metadata` has no models
registered against it yet — see [Status](#status-ui-first-backend-real-db-deferred)
above. Once real models exist:

```bash
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
```

## API overview

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/leads` | Email capture + trial status (before the requirement flow) |
| `POST` | `/attempts` | Submit a requirement (+ optional file, multipart), runs the 5-agent pipeline |
| `POST` | `/modules/{id}/requirements` | Add a requirement bullet to a module |
| `PATCH` | `/modules/{id}/requirements/{req_id}` | Edit a requirement bullet (marks `is_client_edited`) |
| `DELETE` | `/modules/{id}/requirements/{req_id}` | Remove a requirement bullet |
| `PUT` | `/modules/{id}/requirements` | Bulk-replace a module's requirement list — what the frontend actually calls, once per module, on "confirm modules" |
| `POST` | `/attempts/{id}/approve` | Approve a generated demo |
| `POST` | `/attempts/{id}/reject` | Reject a generated demo (consumes a trial) |
| `POST` | `/admin/login` | Admin sign-in → JWT (separate auth from the client flow entirely) |
| `GET` | `/admin/stats` | Dashboard tab: 7/30/90-day counts, approval %, avg trials, premium %, 14-day chart, recent activity |
| `GET` | `/admin/clients` | Clients tab: approved clients, optional `?q=` email search |
| `GET` | `/admin/clients/{id}` | Client detail modal: full attempt history |

All `/admin/*` data routes (stats/clients) require `Authorization: Bearer <token>`
from `/admin/login`.

**The frontend is now actually wired to this backend** — see the root
`README.md` and `../lib/api.js`. The field-mapping issues found during
integration are resolved on the frontend side (module requirements are read
as plain strings, `generationMs` is converted to seconds client-side,
requirement edits sync via the bulk `PUT /modules/{id}/requirements`
endpoint on confirm rather than per-keystroke, `attemptId` is tracked in
`ClientDemoFlow.jsx` state, and the admin client-detail modal does the
second `GET /admin/clients/{id}` fetch on card click). Three backend-side
fixes came out of that pass:

- `ModuleResponse.requirements` is `list[str]`, not a list of objects — the
  frontend renders each entry directly (`<li>{r}</li>`, `<input value={r}>`),
  so the wire shape has to be plain strings. Per-requirement ids/edit-tracking
  still exist server-side and are exposed only by the dedicated
  `POST`/`PATCH`/`DELETE`/`PUT /modules/{id}/requirements` endpoints.
- `RecentActivityItem.attempts` is the full `list[ClientAttempt]`, not a
  precomputed `attemptsCount` — the frontend reads `l.attempts.length`.
- `POST /attempts`'s multipart field is `requirementText` (aliased), matching
  the camelCase convention every other endpoint uses via `CamelModel` —
  it was `requirement_text` and silently inconsistent with the rest of the API.

## Gemini agent pipeline

Five separate, individually-logged calls per attempt (`app/services/agents/`):
`requirement_analyzer` → `module_decomposer` → `category_designer` →
`item_generator` → `evaluator`. Every call's outcome (`success` / `error` /
`rate_limited` / `timeout`) and latency is recorded via
`repository.log_agent_call()` — critical for visibility given the free-tier
rate limits below.

**Model:** `gemini-2.5-flash` (see `GEMINI_MODEL` in `.env`).

**Rate limiting** (`app/core/rate_limiter.py`): a single shared in-memory
sliding-window guard across RPM / RPD / TPM, because free-tier quota is
per Google Cloud project, not per API key — all 5 agents draw from the same
budget. If a call would exceed it, the pipeline raises before calling
Gemini at all, and `POST /attempts` returns `429` with a `Retry-After`
header rather than a queued/hanging request. This guard is single-process;
if this backend ever runs multiple workers/replicas, move the counters to
something shared (Redis) since the quota pool is still just one.

Every Gemini call also gets exponential backoff + jitter (up to 3 retries)
if Gemini itself returns a 429, independent of the local guard above.

## File uploads

`app/services/storage/file_storage.py` stores attachments on local disk
under `FILE_STORAGE_DIR` (served back at `/uploads/...`) and returns a URL
string — never raw bytes into the attempt record. Swap this module's
`save_file()` for an S3-compatible upload once credentials exist; nothing
above it needs to change.

## Known gaps / next steps

- No real Postgres/SQLAlchemy models yet (see [Status](#status-ui-first-backend-real-db-deferred)).
- Exact response field names haven't been checked against the frontend
  components field-by-field yet.
- No automated tests yet.
- The in-memory store is not thread/process-safe beyond a single asyncio
  event loop — fine for one `uvicorn` worker, not for `--workers > 1`.
