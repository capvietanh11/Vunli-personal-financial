# FinMate — P-212 Development Status

AI personal finance assistant. This document tracks **what's actually built and working** in this repo right now, separate from `README_boilerplate.md` (the original course template). Update it as features land.

## Architecture at a glance

```
frontend/  Next.js 15 + React 19 + Tailwind v4   → talks to → src/  FastAPI + LangGraph + SQLite (dev)
```

- Frontend and backend run as two separate dev servers (ports 3000 and 8000).
- **Auth is real**: bcrypt-hashed passwords, JWT sessions in an httpOnly cookie, every API route (except `/auth/*` and `/health`) requires a valid session, and `/admin/*` additionally requires `role=admin`. See "Authentication" below.

## What's built

### Database (SQLite now, PostgreSQL-ready)
- Async SQLAlchemy 2.0 + Alembic migrations in `alembic/`. Switching to production just means changing `DATABASE_URL` (`sqlite+aiosqlite:///...` → `postgresql+asyncpg://...`) — no code changes.
- Tables (`src/db/models.py`): `users`, `categories`, `transactions`, `budgets`, `goals`, `chat_messages`, `agent_logs`, `audit_logs`. Budget "spent" is always computed live from `transactions`, never stored, so it can't drift.
- SQLite foreign-key enforcement is explicitly enabled (`PRAGMA foreign_keys=ON`) so `ondelete=SET NULL`/`CASCADE` actually fire — SQLite ignores them otherwise.
- A pre-existing `user_onboarding` table (PDPA-consent onboarding, from earlier work) is intentionally left unmanaged by these migrations — see the note in `alembic/env.py`.
- `scripts/seed_db.py` (thin wrapper around `src/services/demo_data.py`, also used by the admin "seed" endpoint) seeds 2 demo users, 9 default categories, 10 transactions, 6 budgets, 3 goals.

### Authentication
- Passwords hashed with **bcrypt** (`src/services/auth.py`); sessions are a **JWT in an httpOnly cookie** (`access_token`, 7-day expiry, `SameSite=Lax`) — not readable by frontend JS, mitigates XSS token theft.
- `POST /api/v1/auth/register`, `/login`, `/logout`, `GET /auth/me` (`src/api/auth.py`).
- `get_current_user` / `require_admin` FastAPI dependencies (`src/services/auth.py`) protect every other route. There is **no more `user_id` override or demo-fallback** anywhere — every endpoint acts strictly as whoever the session cookie says is logged in. HITL proposal approve/reject also checks the proposal belongs to the caller (or the caller is an admin).
- Frontend: `frontend/lib/auth-context.tsx` calls `GET /auth/me` on mount to restore session state (no `localStorage` token); `frontend/lib/api.ts`'s fetch wrapper sends `credentials: 'include'` on every call so the cookie round-trips.
- ⚠️ `SECRET_KEY` in `.env.example`/`config.py` defaults to an **insecure placeholder** — fine for local dev, must be overridden (e.g. `python -c "import secrets; print(secrets.token_hex(32))"`) anywhere shared or deployed.

### AI Agent
- Real LangGraph `create_react_agent` (`src/agents/graph.py`) backed by **Gemini 3.1 Flash Lite** (`langchain-google-genai`), one agent instance built per user.
- Tools the agent can actually call:
  - `calculate` — the agent must use this for *any* arithmetic; it's never allowed to compute numbers itself.
  - `get_transactions`, `get_budget_status`, `get_goals` (`src/agents/tools/db_tools.py`) — read the user's real data from the DB.
  - `propose_budget_update`, `propose_create_goal` (`src/agents/tools/action_tools.py`) — the **only** ways the agent can request a data change; it never writes directly.
  - `search_knowledge` (`src/agents/tools/finance_tools.py`) — real RAG over a curated knowledge base, see below.

### RAG knowledge base (real documents, not scraped/fabricated)
- The `search_knowledge` tool is a real retrieval call, not a stub: it embeds the query with Gemini (`models/gemini-embedding-001`) and does a similarity search against a Chroma index (`langchain-chroma`), used for **general budgeting/saving/debt-management advice questions** — never for the user's own numbers, which stay on the DB-read tools above.
- Source documents live in `knowledge_base/*.md` (git-tracked, 8 docs — 50/30/20 rule, emergency fund sizing, debt snowball/avalanche, zero-based budgeting, needs-vs-wants, SMART savings goals, credit-debt traps, sinking funds for irregular expenses), written as generic personal-finance literacy, not investment advice (matches the system prompt's existing "no investment advice" rule) and with no fabricated legal/regulatory citations.
- The persisted vector index (`data/chroma/`, gitignored, path from `Settings.chroma_persist_dir`) is built by `python scripts/ingest_knowledge.py` — run this once after a fresh checkout or whenever a doc under `knowledge_base/` changes. It wipes and rebuilds the whole collection each run, so it's safe to re-run any time.
- **Grounding is enforced, not optional**: the system prompt requires the agent to call `search_knowledge` before answering general advice questions (never answer from parametric knowledge alone) and to cite the source document title inline (e.g. `Theo tài liệu "Quỹ dự phòng khẩn cấp"`) so the answer is checkable against the real doc — verified for real in a manual run: asking "tôi nên để dành bao nhiêu tiền trong quỹ dự phòng khẩn cấp?" made the agent call `search_knowledge`, retrieve the right doc, and cite it by name in the answer.
- **Auditable for free**: every chat turn's tool calls (including the retrieved chunks) are already logged to `agent_logs.tool_calls` (`src/api/routes.py`) and visible in the admin Agent Logs page — no extra plumbing needed to check what an answer was actually grounded in.
- Fails soft everywhere: no index built yet, no `GOOGLE_API_KEY`, or any embedding/query error just makes `search_knowledge` return "no matching document found" rather than breaking the chat turn.

### HITL (Human-in-the-loop) approval flow — real, not mocked
1. Agent decides a budget should change, or the user wants a new savings goal → calls `propose_budget_update` or `propose_create_goal`, which inserts a **pending** row in `audit_logs` (`source=ai_agent`, `approval=pending`) with a JSON `action_payload` describing the exact write (`type: "update_budget"` or `type: "create_goal"`).
2. `/api/v1/chat` scans the tool output for `đề xuất #<id>` and returns those ids as `proposal_ids`; the id is also stamped onto the persisted AI chat message so the "Xem đề xuất" button survives a reload, not just the live response.
3. Frontend chat page shows a "Xem đề xuất" button → opens a modal that fetches the real proposal (`GET /api/v1/proposals/{id}`).
4. User clicks Approve/Reject → `POST /api/v1/proposals/{id}/approve` dispatches on the payload's `type` (upserts the `Budget` row, or inserts a new `Goal` row) or `/reject` (no side effect) — both flip the audit log's `approval`/`result`. Only the proposal's own user (or an admin) may act on it. Verified for real: asked the agent to create a "Mua laptop mới" goal via chat — it proposed rather than wrote directly, picked a contextual 💻 icon on its own, and approving the proposal created the actual `Goal` row.

### Proactive nudges (write-triggered, not scheduled)
- `src/services/notifications.py`: right after a transaction write or goal contribution, checks whether it just pushed a budget across 90%/100% or a goal across 50%/100%, and if so inserts a `notifications` row (`budget_warning`/`budget_exceeded`/`goal_milestone`/`goal_completed`).
- Deduped by comparing against the *tier of the last notification already raised* for that exact budget/goal — so repeatedly saving while already over-budget doesn't spam a new row every time.
- `GET /api/v1/notifications` (`?unread_only=true`), `PATCH /notifications/{id}/read`, `PATCH /notifications/read-all` — all ownership-checked.
- Frontend: the sidebar bell icon (`components/UserSidebarLayout.tsx`) polls every 30s, shows a real unread badge, and opens a dropdown linking to the relevant budget/goal page.
- **Not built**: a true proactive digest that fires without any write (e.g. "you're pacing to overspend by day 20" on a day you didn't log anything) — that needs a scheduler (APScheduler or similar), which was explicitly deferred as bigger/riskier infra.

### Account settings & CSV import
- `PATCH /api/v1/auth/me` (profile: name/email/phone, email-conflict checked) and `POST /api/v1/auth/change-password` (verifies current password, bcrypt-hashes the new one) — both power `/user/settings`, which now edits/persists real data. The three notification-preference toggles on that page are still local-only UI state (no backend concept of per-user notification prefs exists yet) — noted in-page rather than silently faked.
- CSV import is a real two-step flow, not a single black-box upload: `POST /transactions/import-csv/preview` (multipart) parses the file (`src/services/csv_import.py`, stdlib `csv`, no pandas) and returns per-row validation + category matching *without writing anything*; the frontend holds the parsed rows and `POST /transactions/import-csv/confirm` bulk-inserts only the rows the user reviewed and confirmed, tagged `source=csv_import`. A confirmed import also runs the same budget-threshold notification check as a manual transaction.
- Expected CSV columns: `date` (DD/MM/YYYY), `description`, `type` (`thu`/`chi`), `amount` (positive VND integer, sign applied server-side from `type`), `category` (optional, matched case-insensitively), `note` (optional).
- **Real AI category suggestion for unmatched rows** (`src/services/categorization.py`) — the gap a raw bank statement export actually has, since it has no `category` column at all. When the preview request sets `auto_categorize=true` (the frontend always does), every row that didn't exact-match gets batched into **one** Gemini call (`with_structured_output`, not the chat agent — this is a one-shot classification, not a conversation) against the user's real category list, returning a `category_id` + `confidence` per row. Suggestions are shown with a "✨ AI gợi ý (NN%)" badge in an editable dropdown per row — nothing is applied automatically, the user reviews/overrides every row before `confirm` — so this stays HITL in spirit even without a separate approve endpoint, since `confirm` *is* the approval step. Fails soft: no API key or any model error just yields no suggestions (never breaks the preview). Exact-name matches are never sent to the model — only genuinely unmatched rows.

### Admin API & portal
- `src/api/admin.py`, prefixed `/admin`, all routes gated by `require_admin`: list/lock users, category CRUD (with real transaction counts), system stats (success rate, error rate, avg latency, 7-day agent-call chart — all computed from real `agent_logs`), audit-log + agent-log listing, demo-data status/seed/reset.
- All 5 `/admin/*` frontend pages (`dashboard`, `accounts`, `categories`, `demo-data`, `audit`) are wired to this real data — no more hardcoded arrays.

### API endpoints (`src/api/`, all under `/api/v1` unless noted; 🔒 = requires login, 🔒admin = requires `role=admin`)

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Root-level health check |
| POST | `/auth/register` | Create account, sets session cookie |
| POST | `/auth/login` | Verify credentials, sets session cookie |
| POST | `/auth/logout` | Clears session cookie |
| GET | `/auth/me` 🔒 | Current session's user |
| POST | `/chat` 🔒 | Send a message to the agent — single continuous thread per user; last 20 stored messages are fed back as context, and both the user message and reply are persisted |
| GET | `/chat/history` 🔒 | Full conversation thread, oldest first |
| DELETE | `/chat/history` 🔒 | Clears the user's conversation thread |
| GET | `/status` | Whether the LLM API key is configured |
| GET | `/categories` 🔒 | Optional `?type=chi\|thu` filter |
| GET | `/transactions` 🔒 | Filters: `type`, `category_id`, `search`, `page`, `per_page` |
| POST/PUT/DELETE | `/transactions[/{id}]` 🔒 | Create/update/delete — always scoped to the caller |
| GET/POST | `/budgets` 🔒 | `GET` requires `?period=YYYY-MM`; `spent` computed live |
| GET/POST | `/goals` 🔒 | — |
| PATCH | `/goals/{id}/contribute` 🔒 | Add to `saved_amount` |
| GET | `/proposals/{id}` 🔒 | Fetch one HITL proposal (owner or admin only) |
| POST | `/proposals/{id}/approve` \| `/reject` 🔒 | Owner or admin only |
| GET | `/notifications` 🔒 | Optional `?unread_only=true` |
| PATCH | `/notifications/{id}/read` \| `/notifications/read-all` 🔒 | Mark one / all as read |
| PATCH | `/auth/me` 🔒 | Update profile (name/email/phone) |
| POST | `/auth/change-password` 🔒 | Verifies current password first |
| POST | `/transactions/import-csv/preview` 🔒 | Multipart upload; parses + validates, no writes; `auto_categorize=true` runs one batched Gemini call to suggest categories for unmatched rows |
| POST | `/transactions/import-csv/confirm` 🔒 | Bulk-inserts the rows the client sends back |
| POST | `/transactions/ocr/preview` 🔒 | Multipart image upload (JPG/PNG/WEBP); Gemini vision extracts merchant/date/amount + best-matching category, no writes |
| POST | `/transactions/ocr/confirm` 🔒 | Creates the transaction from the (possibly user-edited) extracted fields, `source=ocr` |
| GET/PATCH | `/admin/users[/{id}/status]` 🔒admin | List / lock-unlock accounts |
| GET/POST/PUT/DELETE | `/admin/categories[/{id}]` 🔒admin | Full CRUD, includes `tx_count` |
| GET | `/admin/stats` 🔒admin | Dashboard aggregate stats |
| GET | `/admin/audit-logs` \| `/admin/agent-logs` 🔒admin | Filterable by status/approval |
| GET/POST | `/admin/demo-data/status` \| `/seed` \| `/reset` 🔒admin | — |

### Frontend
- Light theme design system (`frontend/app/globals.css`) applied across every page — white/slate surfaces, emerald green (`#10b981`/`#059669`) primary accent, Inter body + DM Sans headings + JetBrains Mono for figures.
- **Wired to the real backend:** `/user/transactions` (full CRUD incl. edit), `/user/budget` (list/create), `/user/goals` (list/create), `/user/ai-chat` (real chat + real HITL modal + persistent single-thread history that survives page navigation, including the "Xem đề xuất" button on old messages that proposed a change, with a clear-conversation action), `/user/dashboard` (real aggregates), `/user/reports` (real aggregates), `/user/settings` (profile + password), `/user/import-csv` (real parse/preview/confirm), `/user/ocr` (real image upload + Gemini vision extraction + confirm), all `/admin/*` pages, `/login` + `/register` (real auth), and the sidebar notification bell (real unread nudges, polled every 30s).
- `/user/system-states` is a deliberate dev/QA reference page cataloging UI states (loading, empty, error, etc.) — intentionally static, not meant to be wired to live data.

## Known gaps / not-yet-built

- No password reset / email verification flow — register + login only.
- No *scheduled* nudges (a digest that fires on a timer, independent of any write) — only the write-triggered kind above exist; would need a scheduler (APScheduler).
- RAG knowledge base is a small, hand-authored 8-doc corpus, not a large/expanding library — adding real breadth (more topics, longer documents needing chunking) is future work, not a blocker for the current scope.
- Notification *preferences* (the toggles on `/user/settings`) aren't persisted or enforced anywhere yet — the notification system itself always fires regardless of these toggles.

## Running it locally

You need **two terminals** — backend and frontend are separate processes.

### 1. Backend (FastAPI + LangGraph agent)

```bash
# from the repo root
cp .env.example .env          # if you haven't already
# edit .env: set GOOGLE_API_KEY=<your Gemini key>
# edit .env: set SECRET_KEY=<random value> (see .env.example for how to generate one) — required beyond local dev
# DATABASE_URL defaults to sqlite+aiosqlite:///./data/app.db — fine for local dev

pip install -r requirements.txt

# apply DB migrations (creates data/app.db tables if not already present)
python -m alembic upgrade head

# optional: seed demo data (users, categories, transactions, budgets, goals)
python scripts/seed_db.py

# build the RAG knowledge base index (needed once for search_knowledge to return real results —
# without this it still works, just always answers "no matching document found")
python scripts/ingest_knowledge.py

# run the API
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

Sanity check: `http://localhost:8000/api/v1/status` should report `"status": "ready"` once `GOOGLE_API_KEY` is picked up.

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`, log in with a demo account, and use the app. `frontend/lib/api.ts` points at `http://localhost:8000` by default; set `NEXT_PUBLIC_API_URL` if your backend runs elsewhere.

### Demo accounts (real login — bcrypt-verified, real session cookie)

| Role | Email | Password |
|---|---|---|
| User | `user@finmate.vn` | `user123` |
| Admin | `admin@finmate.vn` | `admin123` |

### Running tests

```bash
pytest -q            # backend — 85 tests, isolated in-memory SQLite per test, no real network calls
ruff check src tests  # lint
cd frontend && npm run build   # frontend type-check + build
```
