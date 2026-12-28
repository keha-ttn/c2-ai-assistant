"""Tests for knowledge-pack chunking."""

from pathlib import Path

from app.rag.chunking import chunk_markdown_file

BACKEND_ROOT = Path(__file__).resolve().parents[2]
KB = BACKEND_ROOT.parent / "data" / "support_assistant_rag_knowledge_base"


def test_chunk_sla_document_has_sections() -> None:
    path = KB / "02_priority_and_sla.md"
    chunks = chunk_markdown_file(path)
    assert chunks
    combined = "\n".join(c.text for c in chunks)
    assert "P1" in combined or "Critical" in combined