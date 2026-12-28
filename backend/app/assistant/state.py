"""LangGraph state for the support assistant."""

from __future__ import annotations

from typing import Any, TypedDict

from app.assistant.routing import AssistantRoute
from app.rag.retrieve import RetrievedChunk


class AgentState(TypedDict, total=False):
    user_id: int
    session_id: str
    user_message: str
    history_summary: str
    recent_messages: list[dict[str, str]]
    pending_action: dict[str, Any] | None
    route: AssistantRoute
    rag_chunks: list[RetrievedChunk]
    abstain_rag: bool
    tool_name: str | None
    tool_args: dict[str, Any]
    tool_result: str | None
    tool_error: str | None
    reply: str
    sources: list[str]
    metadata: dict[str, Any]