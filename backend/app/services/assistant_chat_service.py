"""Orchestrate assistant chat: memory, LangGraph, and persistence."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.assistant.gemini_client import GeminiClient, get_gemini_client
from app.assistant.graph import build_assistant_graph
from app.assistant.state import AgentState
from app.core.config import get_settings
from app.repositories.assistant_repository import AssistantRepository
from app.services.assistant_memory_service import AssistantMemoryService


@dataclass
class ChatResult:
    """API response payload for one assistant turn."""

    session_id: str
    reply: str
    sources: list[str]
    quick_replies: list[dict[str, str]]
    metadata: dict[str, Any]


class AssistantChatService:
    """Run one user message through the agent workflow."""

    def __init__(
        self,
        db: Session,
        *,
        gemini: GeminiClient | None = None,
        tools_enabled: bool = True,
    ) -> None:
        settings = get_settings()
        self._db = db
        self._gemini = gemini or get_gemini_client()
        self._memory = AssistantMemoryService(db, settings, self._gemini)
        self._repo = AssistantRepository(db)
        self._tools_enabled = tools_enabled

    def chat(
        self,
        user_id: int,
        message: str,
        session_id: str | None,
    ) -> ChatResult:
        sid = self._memory.ensure_session(user_id, session_id)
        summary, recent, pending = self._memory.load_context(sid)
        graph = build_assistant_graph(
            self._db,
            self._gemini,
            tools_enabled=self._tools_enabled,
        )
        state: AgentState = {
            "user_id": user_id,
            "session_id": sid,
            "user_message": message.strip(),
            "history_summary": summary,
            "recent_messages": recent,
            "pending_action": pending,
        }
        final = graph.invoke(state)
        reply = str(final.get("reply", "")).strip() or (
            "I'm sorry, I couldn't produce a response. Please try again."
        )
        sources = list(final.get("sources") or [])
        metadata: dict[str, Any] = dict(final.get("metadata") or {})
        if final.get("tool_result"):
            metadata["tool_used"] = True
        if final.get("tool_error"):
            metadata["tool_error"] = final["tool_error"]
        if sources:
            metadata["sources"] = sources
        raw_replies = metadata.get("quick_replies")
        quick_replies: list[dict[str, str]] = []
        if isinstance(raw_replies, list):
            for item in raw_replies:
                if (
                    isinstance(item, dict)
                    and item.get("label")
                    and item.get("message")
                ):
                    quick_replies.append(
                        {
                            "label": str(item["label"]),
                            "message": str(item["message"]),
                        },
                    )

        new_pending = final.get("pending_action")
        pending_dict = new_pending if isinstance(new_pending, dict) else None
        self._memory.append_turn(sid, message, reply, metadata=metadata)
        session = self._repo.get_session(sid)
        if session is not None:
            if pending_dict is not None:
                self._repo.update_session_fields(
                    session,
                    pending_action=json.dumps(pending_dict),
                )
            elif pending is not None:
                self._repo.update_session_fields(session, clear_pending=True)
        self._memory.maybe_summarize(sid)
        self._db.commit()
        return ChatResult(
            session_id=sid,
            reply=reply,
            sources=sources,
            quick_replies=quick_replies,
            metadata=metadata,
        )