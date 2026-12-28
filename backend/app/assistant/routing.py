"""Heuristic routing for assistant intents."""

from __future__ import annotations

import re
from enum import StrEnum

_CREATE_RE = re.compile(
    r"\b(create|open|file|raise)\b.*\b(ticket|issue)\b|\b(ticket|issue)\b.*\b(login|password|refund)\b",
    re.I,
)
_STATUS_RE = re.compile(
    r"\b(status|update|progress)\b.*\b(ticket|issue)\b|\bticket\s*#?\s*\d+",
    re.I,
)
_COMMENT_RE = re.compile(r"\b(add|post)\b.*\bcomment\b", re.I)
_CLOSE_RE = re.compile(r"\b(cancel|close)\b.*\b(ticket)\b", re.I)
_POLICY_RE = re.compile(
    r"\b(sla|policy|priority|guideline|faq|how\s+to|resolution|refund\s+policy)\b",
    re.I,
)
_YES_RE = re.compile(r"^\s*(yes|y|confirm|proceed|go ahead|ok|okay)\s*\.?\s*$", re.I)
_NO_RE = re.compile(r"^\s*(no|n|cancel|stop|abort)\s*\.?\s*$", re.I)


class AssistantRoute(StrEnum):
    CONFIRM = "confirm"
    RAG = "rag"
    MCP_READ = "mcp_read"
    MCP_WRITE = "mcp_write"
    CLARIFY = "clarify"
    RESPOND = "respond"


def extract_ticket_id(text: str) -> int | None:
    """Parse a ticket id only from explicit ticket references (not P1, P2, etc.)."""
    ticket_ref = re.search(r"ticket\s*#?\s*(\d{1,8})\b", text, re.I)
    if ticket_ref:
        return int(ticket_ref.group(1))
    hash_ref = re.search(r"#\s*(\d{1,8})\b", text)
    if hash_ref:
        return int(hash_ref.group(1))
    return None


def classify_message(text: str, *, has_pending: bool) -> AssistantRoute:
    """Pick a high-level route before tool execution."""
    stripped = text.strip()
    if has_pending:
        return AssistantRoute.CONFIRM
    if _POLICY_RE.search(stripped):
        return AssistantRoute.RAG
    if (
        _CREATE_RE.search(stripped)
        or _CLOSE_RE.search(stripped)
        or _COMMENT_RE.search(stripped)
    ):
        return AssistantRoute.MCP_WRITE
    if _STATUS_RE.search(stripped) or extract_ticket_id(stripped) is not None:
        return AssistantRoute.MCP_READ
    # General questions default to RAG (abstain if empty).
    return AssistantRoute.RAG


def is_affirmative(text: str) -> bool:
    return bool(_YES_RE.match(text.strip()))


def is_negative(text: str) -> bool:
    return bool(_NO_RE.match(text.strip()))