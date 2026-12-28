# Support Assistant (C2 Chatbot)

AI support assistant integrated with the ticket application: **RAG** over a synthetic knowledge pack, **live ticket tools** (same authorization rules as the REST API), **session memory**, and a **React chat UI**.

Full setup: root [README.md](../README.md) → **C2 AI assistant**. Demo prompts: [artifacts/c2-demo-scenarios.md](../artifacts/c2-demo-scenarios.md).

---

## 1. Capabilities

| Capability | How it works |
|------------|----------------|
| Policy / FAQ answers | Chroma vector search over `data/support_assistant_rag_knowledge_base/`; Gemini answers only from retrieved chunks; **abstains** when nothing is similar enough or the store is empty |
| Live ticket lookup | Search and detail via `tool_handlers` + `TicketAccessPolicy` (creator, assignee, or agent role) |
| Create / comment / close / cancel | Routed to write tools; **create** and **status changes** require explicit **yes/no** confirmation; duplicate ticket hints when creating |
| Conversation memory | Messages in SQLite; rolling recent window + optional Gemini **summarization** after a message threshold |
| Quick replies | Suggested chips (confirm/cancel, pick existing ticket) returned in API metadata and rendered in the UI |

Static knowledge lives in Markdown + Chroma. **Live** tickets, comments, and users are always read/written through authorized service-layer code—not embedded in the vector store.

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│  Frontend: /assistant (AssistantPage)                            │
│  session id in localStorage per demo user; history via GET API   │
└────────────────────────────┬────────────────────────────────────┘
                             │ POST /assistant/chat, GET sessions/*
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  AssistantChatService → LangGraph (build_assistant_graph)        │
│    route → confirm | rag | mcp_read | mcp_write                  │
└───┬──────────────┬─────────────────────┬────────────────────────┘
    │              │                     │
    ▼              ▼                     ▼
 Chroma RAG    GeminiClient          tool_handlers
 (local ST)    (Google AI)           → TicketService / CommentService
```

### LangGraph nodes (`backend/app/assistant/graph.py`)

| Node | Purpose |
|------|---------|
| `route` | `classify_message()` — policy/FAQ → RAG; ticket id/status → read; create/comment/close → write; pending action → confirm |
| `rag` | `retrieve_context()` → grounded answer with `sources` |
| `mcp_read` | Ticket search/detail JSON → Gemini formats a natural-language reply |
| `mcp_write` | Comment (immediate); create/close/cancel (sets `pending_action` + quick replies) |
| `confirm` | Executes or cancels pending create/status after yes/no |

Routing heuristics: `backend/app/assistant/routing.py`.

### Optional MCP server

`backend/mcp_server/server.py` exposes the same ticket operations over **stdio MCP** for external clients. Run with `MCP_USER_ID` set to a seeded user id. The in-app chat uses `tool_handlers` directly (no MCP hop).

---

## 3. Persistence

| Table | Purpose |
|-------|---------|
| `assistant_sessions` | `id` (UUID), `user_id`, `summary`, `pending_action` (JSON), timestamps |
| `assistant_messages` | `role` (`user` \| `assistant`), `content`, `metadata_json` (sources, quick_replies, tool flags) |

Migration: `backend/alembic/versions/a1b2c3d4e5f6_assistant_conversation_tables.py`. See [data-model.md](./data-model.md).

---

## 4. API

Base: `/api/v1/assistant`. Requires `X-User-Id` (same as core API). Details: [api-contract.md](./api-contract.md#assistant-support-chat).

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/assistant/chat` | Send a message; returns `session_id`, `reply`, `sources`, `quick_replies`, `metadata` |
| `GET` | `/assistant/sessions` | List sessions for current user (newest first) |
| `GET` | `/assistant/sessions/{session_id}/messages` | Full history for one session |

`503` if `GEMINI_API_KEY` is missing. `400` if `session_id` belongs to another user. `404` if session not found.

---

## 5. Frontend

| Piece | Location |
|-------|----------|
| Route | `/assistant` ([`frontend/src/router.tsx`](../frontend/src/router.tsx)) |
| Page | [`frontend/src/pages/AssistantPage.tsx`](../frontend/src/pages/AssistantPage.tsx) — chat bubbles, quick-reply chips, “New conversation” |
| Session | [`frontend/src/hooks/useAssistantSession.ts`](../frontend/src/hooks/useAssistantSession.ts) — localStorage + restore latest DB session |
| API client | [`frontend/src/api/assistant.ts`](../frontend/src/api/assistant.ts) |

Nav label: **Assistant** in the app shell sidebar.

---

## 6. Configuration

Set in `backend/.env` (see `backend/.env.example`).

| Variable | Purpose |
|----------|---------|
| `GEMINI_API_KEY` | Required for chat and summarization |
| `GEMINI_MODEL` | Default `gemini-3.5-flash-lite` |
| `CHROMA_PATH` | Vector store directory (default `../data/chroma`) |
| `RAG_KNOWLEDGE_BASE_PATH` | Markdown pack path |
| `EMBEDDING_MODEL` | Local embeddings (default `sentence-transformers/all-MiniLM-L6-v2`) |
| `RAG_TOP_K`, `RAG_MAX_DISTANCE` | Retrieval size and similarity cutoff |
| `ASSISTANT_MAX_RECENT_MESSAGES` | Recent turns loaded into the graph |
| `ASSISTANT_SUMMARIZE_AFTER_MESSAGES` | When to compress history via Gemini |

Ingest KB: `cd backend && uv run python ../scripts/ingest_rag.py`

Smoke test Gemini: `cd backend && uv run python ../scripts/gemini_smoke_test.py`

---

## 7. Tests

| Suite | Path |
|-------|------|
| Assistant API + RAG | `backend/tests/assistant/test_assistant_api.py` |
| Tool handlers | `backend/tests/assistant/test_tool_handlers.py` |
| Access control | `backend/tests/assistant/test_ticket_access.py` (and related) |

Run: `cd backend && uv run pytest tests/assistant/`

Tests patch Gemini with `FakeGemini` for deterministic replies.

---

## 8. Security notes

- Ticket tools enforce the same access rules as REST (`TicketAccessPolicy`); cross-user ticket reads return errors, not data.
- No API keys in the repo; RAG content is synthetic only.
- Write actions that mutate tickets go through confirmation unless the flow is a direct comment (still authorized).
- Treat knowledge-base Markdown and user chat as untrusted input; system prompts define boundaries ([`prompts.py`](../backend/app/assistant/prompts.py)).

---

## Related

- [api-contract.md](./api-contract.md) — request/response shapes
- [architecture.md](./architecture.md) — assistant layer in system view
- [ui-flow.md](./ui-flow.md) — Assistant screen
- [configuration-strategy.md](./configuration-strategy.md) — env loading