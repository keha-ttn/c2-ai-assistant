# Support Ticket Management System

AI-assisted full-stack assessment project for creating, assigning, transitioning, commenting on, searching, and exporting support tickets.

> **Status:** Core ticket app and **C2 support assistant** are implemented — CRUD,
> enforced status state machine, comments, search/filter, CSV export, plus RAG
> chat, live ticket tools, session memory, and `/assistant` UI. Backend and
> frontend tests pass (including `backend/tests/assistant/`).
> Engineering foundation: [docs/project-foundation.md](./docs/project-foundation.md)

## Tech stack

| Layer | Stack |
|-------|--------|
| Backend | Python 3.13+, FastAPI, SQLAlchemy, Alembic, SQLite, UV |
| Frontend | React, TypeScript, Vite, Material UI, TanStack Query, Axios, React Router, React Hook Form, Zod |
| Assistant (C2) | Google Gemini, LangGraph, Chroma, sentence-transformers (local RAG embeddings) |
| Tooling | Ruff, Black, MyPy, Pytest, ESLint, Prettier, Pre-commit, GitHub Actions |

Architecture details: [docs/architecture.md](./docs/architecture.md)

## Prerequisites

- Python 3.13+
- [UV](https://docs.astral.sh/uv/) package manager
- Node.js 20+ (LTS recommended)
- npm
- Git

## Repository structure

```text
new-project/
├── backend/          # FastAPI application (UV)
├── frontend/         # React + Vite SPA
├── data/             # Synthetic datasets (e.g. RAG knowledge pack)
├── docs/             # Planning & architecture (source of truth)
├── artifacts/        # Assessment artifacts
├── scripts/          # Bootstrap / seed / run helpers
├── .github/          # CI, PR & issue templates
└── .cursor/          # Cursor rules
```

Full tree: [docs/directory-structure.md](./docs/directory-structure.md)

## Synthetic RAG knowledge pack (assistant)

Fictional support policies, FAQs, and guides ingested into Chroma for the **Support Assistant** chatbot (static answers only).

| Resource | Path |
|----------|------|
| Knowledge pack (Markdown) | [data/support_assistant_rag_knowledge_base/](./data/support_assistant_rag_knowledge_base/) |
| Ingestion notes | [data/support_assistant_rag_knowledge_base/README.md](./data/support_assistant_rag_knowledge_base/README.md) |

Use these documents for **static** policy and how-to answers. Keep **live** tickets, comments, users, and statuses in the application database and retrieve them through authorized APIs or MCP tools—not by embedding the live database into a vector store. All content is synthetic; do not send client or company confidential data to public LLM APIs.

## Quick start

```bash
git clone <repo-url>
cd new-project
./scripts/bootstrap.sh
```

### Backend

```bash
cd backend
uv sync --group dev
cp .env.example .env
uv run alembic upgrade head            # create the SQLite schema
uv run python ../scripts/seed_db.py    # seed 3 demo users + ~1000 synthetic tickets
uv run uvicorn app.main:app --reload
```

- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

> Data persists in `backend/data/tickets.db`. Re-running the seed script is
> idempotent (users upsert by email; tickets only load when the table is empty).
> To replace ticket data with a fresh ~1000-row synthetic set spanning ~5 years:
>
> ```bash
> uv run python ../scripts/seed_db.py --force
> ```

Useful UV commands:

```bash
uv sync --group dev          # install runtime + dev deps
uv run ruff check app tests  # lint
uv run black app tests       # format
uv run mypy app              # typecheck
uv run pytest                # tests
uv run alembic upgrade head  # migrations (after models exist)
```

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

- App: http://localhost:5173

Useful npm commands:

```bash
npm run dev           # Vite dev server
npm run lint          # ESLint
npm run format        # Prettier write
npm run format:check  # Prettier check
npm run build         # production build
```

### Both servers

```bash
./scripts/run_dev.sh
```

### C2 support assistant (after core app runs)

1. Add `GEMINI_API_KEY` to `backend/.env` (from [Google AI Studio](https://aistudio.google.com/)).
2. Verify the key: `cd backend && uv run python ../scripts/gemini_smoke_test.py`
3. Ingest the knowledge pack: `cd backend && uv run python ../scripts/ingest_rag.py`
4. Apply assistant DB tables if needed: `cd backend && uv run alembic upgrade head`
5. Open **Assistant** at http://localhost:5173/assistant or call `POST /api/v1/assistant/chat` (see [docs/assistant.md](./docs/assistant.md)).
6. Optional stdio MCP server (same ticket tools): `cd backend && MCP_USER_ID=1 uv run python -m mcp_server`

**Behavior (summary):** LangGraph routes each message to RAG (knowledge pack), live ticket read tools, or write flows (create/comment/close with yes/no confirmation). Sessions and history are stored in SQLite; quick-reply chips are returned for confirmations and duplicate-ticket choices. Demo checklist: [artifacts/c2-demo-scenarios.md](./artifacts/c2-demo-scenarios.md).

## Environment variables

### Backend (`backend/.env`)

| Variable | Description | Example |
|----------|-------------|---------|
| `DATABASE_URL` | SQLAlchemy URL | `sqlite:///./data/tickets.db` |
| `CORS_ORIGINS` | Allowed origins (CSV) | `http://localhost:5173` |
| `APP_NAME` | OpenAPI title | `Support Ticket API` |
| `APP_ENV` | `development` \| `production` \| `test` | `development` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `API_V1_PREFIX` | API mount prefix | `/api/v1` |
| `GEMINI_API_KEY` | Google AI Studio key (assistant chat) | *(required for assistant)* |
| `GEMINI_MODEL` | Gemini model id | `gemini-3.5-flash-lite` |
| `CHROMA_PATH` | RAG vector store directory | `../data/chroma` |
| `RAG_KNOWLEDGE_BASE_PATH` | Synthetic Markdown pack | `../data/support_assistant_rag_knowledge_base` |
| `EMBEDDING_MODEL` | Local embedding model | `sentence-transformers/all-MiniLM-L6-v2` |
| `RAG_TOP_K` | Chunks retrieved per question | `4` |
| `RAG_MAX_DISTANCE` | Similarity cutoff (abstain above) | `1.2` |
| `ASSISTANT_MAX_RECENT_MESSAGES` | Recent turns in graph context | `16` |
| `ASSISTANT_SUMMARIZE_AFTER_MESSAGES` | Summarize after N messages | `24` |

### Frontend (`frontend/.env`)

| Variable | Description | Example |
|----------|-------------|---------|
| `VITE_API_URL` | Backend API base | `http://localhost:8000/api/v1` |
| `VITE_DEFAULT_USER_ID` | Demo user for `X-User-Id` | `1` |

Root `.env.example` points at the package-specific examples.

## Development workflow

1. Create a branch: `cursor/<short-description>`
2. Install hooks once: `cd backend && uv run pre-commit install` (from repo root: `uv run --directory backend pre-commit install`)
3. Implement behind thin API / service layers — see Cursor rules under `.cursor/rules/`
4. Run lint, types, and tests before opening a PR
5. Open a PR using the template in `.github/PULL_REQUEST_TEMPLATE.md`

Git conventions: [docs/git-workflow.md](./docs/git-workflow.md)

## Tests

```bash
# Backend — unit + integration (state machine, CRUD, comments, search, export)
cd backend && uv run pytest

# Assistant — RAG, tools, chat API (uses FakeGemini; no live API key required)
cd backend && uv run pytest tests/assistant/

# Frontend — Vitest component/unit tests, then lint + production build
cd frontend && npm test && npm run lint && npm run build
```

## Documentation

| Resource | Path |
|----------|------|
| Docs index | [docs/README.md](./docs/README.md) |
| **Support assistant (chatbot)** | [docs/assistant.md](./docs/assistant.md) |
| Implementation plan | [docs/implementation-plan.md](./docs/implementation-plan.md) |
| API contract | [docs/api-contract.md](./docs/api-contract.md) |
| Acceptance criteria | [docs/acceptance-criteria.md](./docs/acceptance-criteria.md) |
| C2 demo scenarios | [artifacts/c2-demo-scenarios.md](./artifacts/c2-demo-scenarios.md) |
| RAG knowledge pack | [data/support_assistant_rag_knowledge_base/README.md](./data/support_assistant_rag_knowledge_base/README.md) |

## Known limitations (assessment scope)

- No authentication in core; the active user is supplied via the `X-User-Id`
  header (defaulted in the frontend). Impersonation is possible by design and
  documented as accepted risk.
- SQLite is used for local development; single-writer concurrency limits apply.
- API timestamps are serialized without an explicit UTC offset (naive ISO 8601)
  because SQLite stores naive datetimes; values are UTC by convention.
- CSV export returns the caller's own tickets (`created_by = X-User-Id`) and does
  not include a comments column (one row per ticket), per the API contract.
- Assistant requires `GEMINI_API_KEY` and a populated Chroma store for RAG;
  routing uses lightweight regex heuristics (not an LLM classifier). First
  embedding load can be slow on a cold start.

See [docs/security.md](./docs/security.md).
