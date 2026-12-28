"""Chroma vector store for support knowledge chunks."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.api.models.Collection import Collection
from chromadb.types import Metadata
from sentence_transformers import SentenceTransformer

from app.core.config import Settings, get_settings

COLLECTION_NAME = "support_kb"


class RagVectorStore:
    """Persist and query embedded knowledge chunks."""

    def __init__(self, settings: Settings, embedder: SentenceTransformer) -> None:
        self._settings = settings
        self._embedder = embedder
        path = Path(settings.chroma_path)
        if not path.is_absolute():
            backend_root = Path(__file__).resolve().parents[2]
            path = (backend_root / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(path))
        self._collection: Collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def count(self) -> int:
        return self._collection.count()

    def clear(self) -> None:
        name = self._collection.name
        self._client.delete_collection(name)
        self._collection = self._client.get_or_create_collection(
            name=name,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(
        self,
        ids: list[str],
        texts: list[str],
        metadatas: list[Metadata],
    ) -> None:
        embeddings = self._embedder.encode(texts, show_progress_bar=False).tolist()
        self._collection.add(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas,
        )

    def query(
        self,
        query_text: str,
        top_k: int | None = None,
    ) -> tuple[list[str], list[Metadata], list[float]]:
        """Return documents, metadatas, distances (lower is more similar)."""
        k = top_k or self._settings.rag_top_k
        embedding = (
            self._embedder.encode([query_text], show_progress_bar=False).tolist()
        )
        result = self._collection.query(
            query_embeddings=embedding,
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )
        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        return docs, metas, distances


@lru_cache
def get_embedder(model_name: str) -> SentenceTransformer:
    """Load and cache the sentence-transformers model."""
    return SentenceTransformer(model_name)


def get_rag_store() -> RagVectorStore:
    """Build a vector store using application settings."""
    settings = get_settings()
    embedder = get_embedder(settings.embedding_model)
    return RagVectorStore(settings, embedder)