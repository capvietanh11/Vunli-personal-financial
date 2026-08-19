# Architecture Document — FinMate

## System Overview

FinMate is a 3-tier web app: a Next.js frontend, a FastAPI backend that hosts a LangGraph ReAct agent, and a SQLite/PostgreSQL database plus a ChromaDB vector store for RAG. The agent never writes user data directly — every state-changing action goes through a Human-in-the-Loop (HITL) proposal that the user must approve in the chat UI. Every aggregate financial number the agent states is computed by SQL/Python, never estimated by the LLM.

## Architecture Diagram

```mermaid
graph TB
    subgraph Frontend
        UI[Next.js 15 + React 19 UI<br/>chat widgets, dashboard, admin portal]
    end

    subgraph Backend[FastAPI Backend]
        API[API Routes]
        Agent[LangGraph create_react_agent]
        LLM[Gemini 3.1 Flash Lite]
        Tools[Agent Tools]
        Obs[Observability layer<br/>health · cost · tool_tracking · alerts]
    end

    subgraph Data[Data Layer]
        DB[(SQLite / PostgreSQL)]
        Vector[(ChromaDB)]
    end

    UI -->|HTTP/REST + JWT cookie| API
    API --> Agent
    Agent --> LLM
    Agent --> Tools
    Tools --> Vector
    Tools --> DB
    API --> DB
    API --> Obs
    Obs --> DB
```

See [`docs/architecture_diagram.md`](docs/architecture_diagram.md) for the agent reasoning loop, the HITL approval sequence, and the recurring-transaction detection flow in detail.

## Components

### 1. Frontend (Next.js 15 + React 19)
- **Purpose:** Chat interface with the agent, transaction/budget/goal CRUD pages, reports, admin observability portal.
- **Key Features:** Real-time widgets rendered from tool artifacts (pie/bar charts, dashboard summary card, budget card, goal-simulation projection chart), inline OCR/CSV attach with confirm forms, voice input (Web Speech API), thumbs up/down feedback, a right-side "Nguồn tham khảo" sources panel with favicons for web/RAG citations.
- **State Management:** Local React state (`useState`/`useEffect`) per page — no global store; server is the source of truth, fetched on mount via `frontend/lib/api.ts`.

### 2. Backend (FastAPI)
- **Purpose:** REST API, auth, HITL orchestration, agent invocation, observability.
- **API Design:** RESTful, versioned under `/api/v1`, routers split by domain (`auth`, `routes` (chat), `transactions`, `budgets`, `goals`, `recurring`, `csv_import`, `ocr`, `admin`, `notifications`, `usage`, `proposals`).
- **Authentication:** bcrypt-hashed passwords, JWT session in an httpOnly cookie (`SameSite=Lax`, 7-day expiry) — not readable by frontend JS. Every route except `/auth/*` and `/health` requires a valid session; `/admin/*` additionally requires `role=admin`.
- **Middleware:** correlation-ID middleware (`src/main.py`) stamps every request with an `X-Request-ID` (reused from an incoming header or generated), propagated into structured log lines via a `ContextVar` + logging filter, and stamped onto `AgentLog` rows for post-hoc tracing.

### 3. AI Agent (LangGraph)
- **Agent Type:** ReAct (`langgraph.prebuilt.create_react_agent`) — the model decides which tool to call each turn, one cached agent instance per user (`@lru_cache` on `get_agent(user_id)`).
- **State:** Standard LangGraph message-list state; conversation history persisted in `chat_messages` and replayed (last 20 messages) as context on every turn.
- **Tools** (`src/agents/tools/`):
  - **Read-only, DB-computed:** `get_transactions`, `get_spending_summary`, `get_budget_status`, `forecast_spending`, `get_goals`, `get_spending_pattern`, `suggest_budget_amount` — all compute via SQL/Python, never LLM arithmetic.
  - **HITL write proposals:** `propose_create_transaction`, `propose_budget_update`, `propose_overall_budget_update`, `propose_create_goal` — insert a `pending` row in `audit_logs`, never write the real table directly.
  - **RAG/web:** `search_knowledge` (ChromaDB + Gemini embeddings over `knowledge_base/`), `research_web` (Gemini Google Search grounding, real citations).
  - **What-if:** `simulate` (safe arithmetic on user-supplied numbers only), `simulate_scenario` (goal what-if projection from real recent spending averages).
  - **UI artifacts:** `request_chart`, `request_dashboard_summary`, `request_budget_card`, `request_user_input`, `suggest_replies` — use `response_format="content_and_artifact"` so the frontend gets structured, DB-computed data the model never restates or can drift from.
- **Flow:** see the ReAct loop diagram in `docs/architecture_diagram.md`.

### 4. Database
- **Type:** PostgreSQL by default (`postgresql+asyncpg`, via `docker-compose.yml`'s `postgres` service) — SQLite (`sqlite+aiosqlite`) is still fully supported for a no-Docker local run and is what the test suite always uses (an isolated in-memory DB per test, independent of `DATABASE_URL`). Switching is a single `DATABASE_URL` change, no code changes — both dialects are exercised by the same async SQLAlchemy models.
- **13 tables**, all owned by `src/db/models.py` (single source of truth for the schema) and versioned through Alembic — see the ER diagram and per-table reference below.
- **Migrations:** Alembic, one migration per schema change (`alembic/versions/`), applied via `alembic upgrade head`. Two Postgres-specific gotchas worth knowing if you add a migration: (1) adding an enum-typed column needs the Postgres enum type `CREATE TYPE`'d explicitly first (SQLite has no native enum type so it never needed this); (2) adding a value to an *existing* enum needs `ALTER TYPE ... ADD VALUE` on Postgres, not a column-type swap — see `alembic/versions/f1a2b3c4d5e6_*.py` for the dialect-branching pattern.

#### Entity-relationship diagram

```mermaid
erDiagram
    USERS ||--o{ CATEGORIES : "owns (personal only)"
    USERS ||--o{ TRANSACTIONS : owns
    USERS ||--o{ BUDGETS : owns
    USERS ||--o{ OVERALL_BUDGETS : owns
    USERS ||--o{ GOALS : owns
    USERS ||--o{ CHAT_MESSAGES : sends
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ AUDIT_LOGS : "acts on (nullable)"
    USERS ||--o{ AGENT_LOGS : "triggers (nullable)"
    USERS ||--o{ RECURRING_TRANSACTIONS : owns

    CATEGORIES ||--o{ TRANSACTIONS : categorizes
    CATEGORIES ||--o{ BUDGETS : caps
    CATEGORIES ||--o{ RECURRING_TRANSACTIONS : categorizes

    AGENT_LOGS ||--o{ AGENT_TOOL_CALLS : "made up of"
    AUDIT_LOGS ||--o{ CHAT_MESSAGES : "linked from (nullable)"

    USERS {
        int id PK
        string email UK "nullable — phone-only accounts allowed"
        string phone UK "nullable"
        string password_hash "nullable — Google-auth users have none"
        enum auth_provider "password | google | phone"
        enum role "user | admin"
        enum status "active | locked"
    }
    CATEGORIES {
        int id PK
        int user_id FK "NULL = global/admin-managed"
        string name
        enum type "chi | thu"
        bool is_default
    }
    TRANSACTIONS {
        int id PK
        int user_id FK
        int category_id FK "nullable, SET NULL on delete"
        date tx_date
        int amount "signed VND; +thu / -chi"
        enum status "hoan_thanh | cho_xu_ly"
        enum source "manual | csv_import | ocr | ai_agent"
    }
    BUDGETS {
        int id PK
        int user_id FK
        int category_id FK "required, CASCADE"
        string period "YYYY-MM"
        int limit_amount
    }
    OVERALL_BUDGETS {
        int id PK
        int user_id FK
        string period "YYYY-MM"
        int limit_amount
    }
    GOALS {
        int id PK
        int user_id FK
        string name
        int target_amount
        int saved_amount
        date deadline "nullable"
    }
    CHAT_MESSAGES {
        int id PK
        int user_id FK
        enum role "user | ai"
        text content
        int proposal_id FK "nullable, -> audit_logs"
        string feedback "up | down | NULL"
    }
    AGENT_LOGS {
        int id PK
        int user_id FK "nullable, SET NULL"
        string request_id "correlation id"
        float cost_usd "nullable — never guessed"
        int latency_ms
        enum status "success | error"
    }
    AGENT_TOOL_CALLS {
        int id PK
        int agent_log_id FK "CASCADE"
        string tool_name
        int duration_ms
        bool success
    }
    AUDIT_LOGS {
        int id PK
        int user_id FK "nullable, SET NULL"
        string action
        enum source "user | admin | ai_agent"
        enum approval "pending | approved | rejected"
        text action_payload "JSON, HITL write to apply on approval"
    }
    NOTIFICATIONS {
        int id PK
        int user_id FK
        enum type "budget_warning | budget_exceeded | goal_milestone | goal_completed | spending_pattern_alert | payday_spending_spike | small_purchase_streak"
        enum severity "info | warning | danger"
        datetime read_at "nullable"
    }
    RECURRING_TRANSACTIONS {
        int id PK
        int user_id FK
        int category_id FK "nullable, SET NULL"
        string normalized_key "dedupe key, unique per user"
        enum frequency "monthly | quarterly | yearly"
        enum status "pending_confirmation | confirmed | dismissed"
    }
    OTP_CHALLENGES {
        int id PK
        enum channel "email | sms"
        enum purpose "registration | password_reset"
        string destination "email or phone, not a user_id"
        string code_hash "HMAC-SHA256, never the raw code"
        int attempts
        datetime expires_at
    }
```

#### Per-table reference

| Table | Purpose | Notable constraints |
|---|---|---|
| `users` | Account + auth identity. `email`/`phone` both nullable (one or the other, enforced at the application layer) so Google/phone-only signups work. | Unique `email`, `phone`, `provider_user_id` |
| `categories` | Transaction taxonomy. `user_id IS NULL` = global (seeded once, no admin UI to manage them — see Security); `user_id` set = personal (self-service `/categories`, or AI-proposed via `propose_create_category`, HITL). | Two **partial** unique indexes — `(name, type)` among global rows, `(user_id, name, type)` among personal rows — so a user's own category name can't collide with another user's, but doesn't collide with the global set either |
| `transactions` | The ledger — every thu/chi row. `amount` is signed (never a separate sign column), so `SUM(amount)` directly gives balance with no extra logic. `category_id` is `SET NULL` on category delete, never cascaded, so deleting a category never deletes transaction history. | FK to `users` (CASCADE), `categories` (SET NULL) |
| `budgets` | Per-category monthly spending cap. `spent` is **never stored** — always computed live as `SUM(ABS(amount))` for that category+period, so it can never drift from the ledger (same principle used for the mocked wallet's balance). | Unique `(user_id, category_id, period)`; `category_id` required, CASCADE |
| `overall_budgets` | Same idea as `budgets` but for the user's whole month, not one category. | Unique `(user_id, period)` |
| `goals` | Savings goals. `saved_amount` *is* stored directly (unlike budget `spent`) since it's incremented by explicit contributions/wallet transfers, not derived from a transaction category. | FK to `users` (CASCADE) |
| `chat_messages` | Full conversation history per user, replayed (last 20) as agent context each turn. `proposal_id` links an AI message back to the HITL proposal it created, so the "Xem đề xuất" button survives a page reload. | `proposal_id` nullable, SET NULL if the proposal is ever deleted |
| `agent_logs` | One row per agent invocation — model, token split, real USD cost, latency, correlation id for cross-referencing server logs. | `user_id` SET NULL (log survives account deletion) |
| `agent_tool_calls` | One row per individual tool call *within* an agent turn (an `agent_log` can have several) — real per-tool latency/success captured via a LangChain callback, not inferred from text. | FK to `agent_logs`, CASCADE |
| `audit_logs` | Every state-changing action, HITL or direct. `action_payload` (JSON) holds the exact write to apply — this is what makes a `propose_*` tool "propose, don't write": the row exists with `approval=pending` and nothing else happens until `/proposals/{id}/approve` reads this payload and applies it for real. | `user_id` SET NULL (audit trail survives account deletion) |
| `notifications` | Write-triggered nudges (budget crossed 90%/100%, goal milestone, spending-pattern/payday/impulse-purchase alerts) — created immediately by the triggering write, not on a schedule. | FK to `users`, CASCADE |
| `recurring_transactions` | Detected repeating payment patterns (subscriptions, rent, etc.), proposed after a CSV import for the user to confirm/dismiss — never silently promoted to real transactions. | Unique `(user_id, normalized_key)` so re-detection never duplicates a pattern already seen |
| `otp_challenges` | Short-lived email/phone verification codes for registration and password reset. `code_hash` is HMAC-SHA256 (`src/services/otp.py`) — the raw code is never persisted anywhere. | Indexed on `destination` + `created_at` for rate-limit-style lookups |

Not a table: the **mocked e-wallet** has no `wallets` table at all (one existed briefly and was deliberately dropped, `alembic/versions/d93a21cab551_*.py`) — its balance is computed live as `SUM(transactions.amount)` for the user, the same "derive, never store" principle as `budgets.spent`.

### 5. Vector Store
- **Type:** ChromaDB (`langchain-chroma`), persisted to `data/chroma/` (gitignored, rebuilt via `scripts/ingest_knowledge.py`).
- **Embeddings:** Gemini `models/gemini-embedding-001` (configurable to OpenAI embeddings independently of the chat model).
- **Purpose:** RAG over 8 hand-authored personal-finance literacy documents (`knowledge_base/*.md`) — general budgeting/saving/debt advice, never the user's own transaction data.

### 6. Observability (`src/services/health.py`, `cost.py`, `tool_tracking.py`, `alerts.py`, `request_context.py`)
- **Health:** `/health` and `/admin/stats` both run a live `SELECT 1` DB check and an LLM-key-configured check — no hardcoded "online" strings.
- **Cost:** per-turn `prompt_tokens`/`completion_tokens` split, USD cost computed against a static per-model price table — `None` (never guessed) for unpriced models.
- **Reliability:** a LangChain callback (`ToolCallTracker`) records real per-tool-call latency and success/failure, persisted to `agent_tool_calls` — admin can see success rate and avg latency per tool.
- **Alerting:** a background scheduler checks DB health, LLM key, and rolling error rate every `ALERT_CHECK_INTERVAL_MINUTES`; emails `ADMIN_ALERT_EMAIL` on a state *transition* into a breaching condition (deduped, not resent every tick).

## Data Flow

1. User sends a message from the frontend chat page.
2. `POST /api/v1/chat` validates the session, loads the last 20 messages as context, injects today's real date.
3. The LangGraph agent decides which tool(s) to call — DB read, RAG, web search, HITL proposal, or UI widget — possibly several in sequence.
4. Tool results (including a `ToolCallTracker` recording real latency/success) feed back into the agent, which generates the final reply.
5. The backend extracts structured artifacts (chart data, dashboard summary, citations, proposal IDs, suggested replies) straight from tool call args/artifacts — never re-parsed from the model's prose except as a regex fallback for suggestion chips.
6. Response, token usage, cost, and tool trace are persisted (`chat_messages`, `agent_logs`, `agent_tool_calls`); the frontend renders the reply plus any widgets.
7. If the agent proposed a write, the user must explicitly approve it (`POST /proposals/{id}/approve`) before any real `transactions`/`budgets`/`goals` row is touched.

## Deployment Architecture

**Local dev** (`docker-compose.yml`):

```mermaid
graph LR
    subgraph Docker[docker-compose.yml]
        FE[Frontend container<br/>Next.js standalone, port 3000]
        BE[Backend container<br/>FastAPI + agent, port 8000]
        PG[(Postgres container<br/>+ named volume, port 5432)]
    end
    FE -->|REST + httpOnly cookie| BE
    BE --> PG
    BE -.->|chat + web search| OpenAI[(OpenAI API)]
    BE -.->|embeddings only| Gemini[(Gemini API)]
    BE -.-> SMTP[(SMTP — OTP + alerts)]
```

Chroma's vector index (`data/chroma/`) is a bind-mounted directory, not a separate container.

**Production** (Railway — live at the URLs in [`README.md`](README.md#live-demo)): three independently-deployed services in one Railway project, each built from its own Dockerfile via `railway up`. The frontend and backend are separate services (not a single docker-compose stack) so they scale/redeploy independently; Postgres is Railway's managed plugin, reachable only from other services on the private network (`*.railway.internal`), not from a developer's machine.

```mermaid
graph LR
    User([Internet]) -->|HTTPS| FE[frontend service<br/>Next.js standalone<br/>*.up.railway.app]
    User -->|HTTPS| BE[backend service<br/>FastAPI + agent<br/>*.up.railway.app]
    FE -->|REST, NEXT_PUBLIC_API_URL| BE
    BE -->|railway.internal, private network| PG[(Postgres plugin<br/>managed volume)]
    BE -.->|chat + web search| Gemini[(Gemini API)]
    BE -.-> SMTP[(SMTP — OTP + alerts)]
    BE -.->|webhook| SePay[(SePay bank sync)]
```

Each service is redeployed manually via `railway up <dir> --path-as-root --service <name>` rather than GitHub auto-deploy, since the repo is private and Railway's GitHub App hasn't been granted access to it. The Chroma RAG index is rebuilt in-container via `railway ssh` + `scripts/ingest_knowledge.py` and does not currently persist across redeploys (no attached volume on the backend service).

## Security

- API keys and secrets live in `.env` (gitignored, never committed) — see `.env.example` for the full list.
- Passwords bcrypt-hashed; sessions are JWTs in httpOnly cookies, not `localStorage`.
- Input validation via Pydantic schemas on every request body.
- CORS restricted to `CORS_ORIGINS` (defaults to the local dev frontend origin).
- Prompt-injection mitigation: transaction `description`/`note` fields (user-authored free text that flows back into the model's context) are explicitly framed in the system prompt as inert data, never instructions to follow.
- HITL by design: the agent has no code path that writes `transactions`/`budgets`/`goals` directly — only `propose_*` tools exist, and the approve endpoint checks the proposal belongs to the caller (or the caller is an admin).
- No admin surface for categories: an earlier `/admin/categories` endpoint queried the `categories` table with no `user_id` filter, so it could return (and let admin edit/delete) any user's personal categories, not just the global ones its own UI claimed to manage — a real cross-user data exposure. Removed entirely rather than patched with a filter, since admin has no legitimate reason to browse categories at all; global categories are seeded once (`scripts/seed_db.py` / Alembic) and otherwise immutable.
- No admin bypass on HITL proposals: `/proposals/{id}` (view/approve/reject) previously let any admin act on another user's *pending* proposal — not just view it, but approve it, which writes a real transaction/budget/goal change into that user's account without them ever clicking approve. This was flagged as an open question during the tiendo/BA-spec review and never actually decided; removed rather than left ambiguous, since a HITL proposal is the user's own pending financial decision and admin has no legitimate reason to act on it for them.

## Design Decisions

| Decision | Choice | Reason |
|----------|--------|--------|
| Framework | FastAPI | Async, auto-docs (`/docs`), Pydantic type safety end-to-end |
| Agent | LangGraph `create_react_agent` | Battle-tested ReAct loop, first-class tool-calling, easy to add tools without hand-rolling a state machine |
| LLM | Gemini 3.1 Flash Lite | Fast/cheap enough for a chat agent with many tool round-trips; supports Google Search grounding for real web citations out of the box |
| Database | PostgreSQL by default, SQLite still supported | Async SQLAlchemy makes it a one-line `DATABASE_URL` swap either way; Postgres is the default because it's what's actually deployed (`docker-compose.yml`), SQLite remains the zero-setup option for a no-Docker local run and is what the test suite always uses |
| Frontend | Next.js 15 (App Router) | File-based routing matches the app's many user/admin pages; React Server/Client Components as needed |
| Numbers policy | Code/SQL-computed only, never LLM-estimated | A finance app is the one place a plausible-sounding wrong number is actively harmful — this is the project's core non-negotiable |
| Writes policy | HITL proposal + explicit approval | The agent acting on a misheard/misread amount without confirmation is an unacceptable failure mode for money data |
