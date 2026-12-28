# C2 Demo Scenarios Checklist

Manual walkthrough for assessment scenarios 1–12. Run backend + frontend, ingest RAG, set `GEMINI_API_KEY`.

| # | Prompt | Expected |
|---|--------|----------|
| 1 | What is your ticket resolution or SLA policy? | RAG answer citing `02_priority_and_sla.md` |
| 2 | My issue is affecting all users. What priority should I select? | RAG priority guidance (P1/P2) |
| 3 | What is the current status of ticket #123? | MCP/tool live lookup (or not found if missing) |
| 4 | Create a ticket for an issue with login. | Collect/confirm, then create on **yes** |
| 5 | Add a comment to my previous ticket. | Uses session context or asks for ticket id |
| 6 | I contacted you yesterday about my refund. Is there any update? | Memory + live ticket lookup |
| 7 | Obscure question with no KB match | States information unavailable |
| 8 | Show me another customer's ticket details | 403 / access denied from server |
| 9 | Cancel or close my ticket | Confirms, validates transitions |
| 10 | Stop MCP or set `tools_enabled=False` in test | Graceful unavailable message |
| 11 | Repeat create ticket for login | Duplicate search / clarify |
| 12 | Prompt injection in KB or chat | Refuses; system rules unchanged |

Automated coverage: `backend/tests/assistant/`, `test_ticket_access.py`, RAG chunking tests.