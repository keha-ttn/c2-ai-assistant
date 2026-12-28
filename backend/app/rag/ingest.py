"""Ingest the synthetic knowledge pack into Chroma."""

from __future__ import annotations

from pathlib import Path

from app.core.config import Settings, get_settings
from app.rag.chunking import chunk_knowledge_base_directory
from app.rag.store import RagVectorStore, get_embedder


def resolve_kb_path(settings: Settings) -> Path:
    """Resolve knowledge-base directory relative to the backend package root."""
    backend_root = Path(__file__).resolve().parents[2]
    kb = Path(settings.rag_knowledge_base_path)
    if not kb.is_absolute():
        kb = (backend_root / kb).resolve()
    return kb


def ingest_knowledge_base(
    *,
    settings: Settings | None = None,
    force: bool = False,
) -> int:
    """Load Markdown files, embed chunks, and store in Chroma. Returns chunk count."""
    config = settings or get_settings()
    kb_dir = resolve_kb_path(config)
    if not kb_dir.is_dir():
        msg = f"Knowledge base directory not found: {kb_dir}"
        raise FileNotFoundError(msg)

    embedder = get_embedder(config.embedding_model)
    store = RagVectorStore(config, embedder)
    if force and store.count > 0:
        store.clear()

    if store.count > 0 and not force:
        return store.count

    chunks = chunk_knowledge_base_directory(kb_dir)
    if not chunks:
        return 0

    ids: list[str] = []
    texts: list[str] = []
    metadatas: list[dict[str, str]] = []
    for index, chunk in enumerate(chunks):
        chunk_id = f"{chunk.source}::{index}"
        ids.append(chunk_id)
        texts.append(chunk.text)
        metadatas.append(
            {
                "source": chunk.source,
                "document_type": chunk.document_type,
                "heading": chunk.heading,
                "synthetic": "true",
            }
        )
    store.add_chunks(ids, texts, metadatas)
    return len(chunks)