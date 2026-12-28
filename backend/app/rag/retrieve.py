"""Retrieve grounded context from the knowledge vector store."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import get_settings
from app.rag.store import RagVectorStore, get_rag_store


@dataclass(frozen=True)
class RetrievedChunk:
    """A knowledge chunk suitable for prompting."""

    text: str
    source: str
    document_type: str
    heading: str
    distance: float


@dataclass(frozen=True)
class RetrievalResult:
    """Outcome of a RAG lookup."""

    chunks: list[RetrievedChunk]
    abstain: bool


def retrieve_context(
    query: str,
    store: RagVectorStore | None = None,
) -> RetrievalResult:
    """Return top chunks or mark abstain when nothing is sufficiently similar."""
    settings = get_settings()
    vector_store = store or get_rag_store()
    if vector_store.count == 0:
        return RetrievalResult(chunks=[], abstain=True)

    docs, metas, distances = vector_store.query(query)
    chunks: list[RetrievedChunk] = []
    for doc, meta, distance in zip(docs, metas, distances, strict=True):
        if distance > settings.rag_max_distance:
            continue
        chunks.append(
            RetrievedChunk(
                text=doc,
                source=str(meta.get("source") or ""),
                document_type=str(meta.get("document_type") or ""),
                heading=str(meta.get("heading") or ""),
                distance=float(distance),
            )
        )
    abstain = len(chunks) == 0
    return RetrievalResult(chunks=chunks, abstain=abstain)