# Synthetic RAG Knowledge Pack

Fictional Markdown documents for the **Support Assistant** chatbot in this repo.

## Ingest (this project)

From the repo root:

```bash
cd backend && uv run python ../scripts/ingest_rag.py
```

This chunks Markdown by heading, attaches metadata (`source`, `document_type`, …), embeds with `sentence-transformers/all-MiniLM-L6-v2`, and writes to `data/chroma/` (path configurable via `CHROMA_PATH`). Runtime retrieval and abstain logic live in `backend/app/rag/`.

See [docs/assistant.md](../../docs/assistant.md) and the root [README.md](../../README.md) (C2 section).

## Ingestion design (reference)

1. Load Markdown documents.
2. Split by headings/sections, preserving table context.
3. Add metadata: `source`, `document_type`, `version`, `synthetic`.
4. Generate embeddings and store chunks in Chroma (implemented here).
5. Retrieve relevant chunks for policy/how-to questions and cite source documents in answers.
6. Abstain when retrieved context is insufficient.

## Important separation
Use these static documents for RAG: policies, guides, FAQs and product descriptions.
Keep live tickets, comments, users, assignments and current statuses in the application database. Retrieve those through authorized APIs/MCP tools, not by embedding the live database into the vector store.

All policies, SLA values and product names are fictional assessment examples. Use synthetic data only. Do not send company/client/customer confidential data to public or free LLM services.
