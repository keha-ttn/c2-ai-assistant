"""Split Markdown knowledge-pack files into retrieval chunks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DocumentChunk:
    """A slice of a knowledge document ready for embedding."""

    text: str
    source: str
    document_type: str
    heading: str


_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)$", re.MULTILINE)


def _infer_document_type(filename: str) -> str:
    name = filename.lower()
    if "faq" in name:
        return "faq"
    if "policy" in name or "sla" in name or "priority" in name:
        return "policy"
    if "troubleshoot" in name:
        return "troubleshooting"
    return "guide"


def chunk_markdown_file(path: Path) -> list[DocumentChunk]:
    """Split a Markdown file by headings, keeping section body with its title."""
    raw = path.read_text(encoding="utf-8")
    if path.name.upper() == "README.MD":
        return []

    document_type = _infer_document_type(path.name)
    source = path.name
    chunks: list[DocumentChunk] = []
    matches = list(_HEADING_RE.finditer(raw))
    if not matches:
        text = raw.strip()
        if text:
            chunks.append(
                DocumentChunk(
                    text=text,
                    source=source,
                    document_type=document_type,
                    heading="(document)",
                )
            )
        return chunks

    if matches[0].start() > 0:
        preamble = raw[: matches[0].start()].strip()
        if preamble:
            chunks.append(
                DocumentChunk(
                    text=preamble,
                    source=source,
                    document_type=document_type,
                    heading="Introduction",
                )
            )

    for index, match in enumerate(matches):
        heading = match.group(2).strip()
        body_start = match.end()
        body_end = matches[index + 1].start() if index + 1 < len(matches) else len(raw)
        body = raw[body_start:body_end].strip()
        section_text = f"# {heading}\n\n{body}".strip()
        if section_text:
            chunks.append(
                DocumentChunk(
                    text=section_text,
                    source=source,
                    document_type=document_type,
                    heading=heading,
                )
            )
    return chunks


def chunk_knowledge_base_directory(kb_dir: Path) -> list[DocumentChunk]:
    """Chunk every Markdown file under the knowledge pack directory."""
    all_chunks: list[DocumentChunk] = []
    for path in sorted(kb_dir.glob("*.md")):
        all_chunks.extend(chunk_markdown_file(path))
    return all_chunks