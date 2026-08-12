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
- **Type:** SQLite for local dev (`sqlite+aiosqlite`), PostgreSQL-ready for prod (`postgresql+asyncpg`) — switching is a single `DATABASE_URL` change, no code changes.
- **Tables:** `users`, `categories`, `transactions`, `budgets`, `overall_budgets`, `goals`, `chat_messages`, `agent_logs`, `agent_tool_calls`, `audit_logs`, `notifications`, `recurring_transactions`, `otp_challenges`.
- **Migrations:** Alembic, one migration per schema change (`alembic/versions/`), applied via `alembic upgrade head`.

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

```mermaid
graph LR
    subgraph Docker
        FE[Frontend Container]
        BE[Backend Container]
        DB_C[(Database Container/Volume)]
    end
    FE --> BE --> DB_C
    BE -.-> Gemini[(Gemini API)]
    BE -.-> SMTP[(SMTP — OTP + alerts)]
```

## Security

- API keys and secrets live in `.env` (gitignored, never committed) — see `.env.example` for the full list.
- Passwords bcrypt-hashed; sessions are JWTs in httpOnly cookies, not `localStorage`.
- Input validation via Pydantic schemas on every request body.
- CORS restricted to `CORS_ORIGINS` (defaults to the local dev frontend origin).
- Prompt-injection mitigation: transaction `description`/`note` fields (user-authored free text that flows back into the model's context) are explicitly framed in the system prompt as inert data, never instructions to follow.
- HITL by design: the agent has no code path that writes `transactions`/`budgets`/`goals` directly — only `propose_*` tools exist, and the approve endpoint checks the proposal belongs to the caller (or the caller is an admin).

## Design Decisions

| Decision | Choice | Reason |
|----------|--------|--------|
| Framework | FastAPI | Async, auto-docs (`/docs`), Pydantic type safety end-to-end |
| Agent | LangGraph `create_react_agent` | Battle-tested ReAct loop, first-class tool-calling, easy to add tools without hand-rolling a state machine |
| LLM | Gemini 3.1 Flash Lite | Fast/cheap enough for a chat agent with many tool round-trips; supports Google Search grounding for real web citations out of the box |
| Database | SQLite (dev) → PostgreSQL (prod) | Zero-setup local dev; async SQLAlchemy makes the prod swap a one-line `DATABASE_URL` change |
| Frontend | Next.js 15 (App Router) | File-based routing matches the app's many user/admin pages; React Server/Client Components as needed |
| Numbers policy | Code/SQL-computed only, never LLM-estimated | A finance app is the one place a plausible-sounding wrong number is actively harmful — this is the project's core non-negotiable |
| Writes policy | HITL proposal + explicit approval | The agent acting on a misheard/misread amount without confirmation is an unacceptable failure mode for money data |
