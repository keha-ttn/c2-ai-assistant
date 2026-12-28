"""Read persisted assistant conversation history for the API."""

from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy.orm import Session


def _truncate_preview(text: str | None, *, max_len: int = 120) -> str | None:
    if not text:
        return None
    trimmed = text.strip().replace("\n", " ")
    if len(trimmed) <= max_len:
        return trimmed
    return f"{trimmed[: max_len - 1]}…"

from app.repositories.assistant_repository import AssistantRepository


@dataclass(frozen=True)
class HistoryMessage:
    """One stored chat turn."""

    role: str
    content: str
    sources: list[str]
    quick_replies: list[dict[str, str]]


@dataclass(frozen=True)
class SessionSummary:
    """Assistant session row for conversation list."""

    session_id: str
    updated_at: str
    preview: str | None
    message_count: int


class AssistantHistoryService:
    """Load messages for a session owned by the current user."""

    def __init__(self, db: Session) -> None:
        self._repo = AssistantRepository(db)

    def list_sessions(self, user_id: int, *, limit: int = 20) -> list[SessionSummary]:
        rows = self._repo.list_sessions_for_user(user_id, limit=limit)
        summaries: list[SessionSummary] = []
        for row in rows:
            previews = self._repo.get_latest_message_preview(row.id)
            count = self._repo.count_messages(row.id)
            summaries.append(
                SessionSummary(
                    session_id=row.id,
                    updated_at=row.updated_at.isoformat() if row.updated_at else "",
                    preview=_truncate_preview(previews),
                    message_count=count,
                ),
            )
        return summaries

    def get_history(self, user_id: int, session_id: str) -> list[HistoryMessage]:
        session = self._repo.get_session(session_id)
        if session is None:
            msg = "Session not found"
            raise ValueError(msg)
        if session.user_id != user_id:
            msg = "Session does not belong to this user"
            raise ValueError(msg)
        rows = self._repo.list_messages(session_id)
        history: list[HistoryMessage] = []
        for row in rows:
            if row.role not in {"user", "assistant"}:
                continue
            sources: list[str] = []
            quick_replies: list[dict[str, str]] = []
            if row.metadata_json and row.role == "assistant":
                try:
                    meta = json.loads(row.metadata_json)
                    raw = meta.get("sources")
                    if isinstance(raw, list):
                        sources = [str(s) for s in raw]
                    raw_replies = meta.get("quick_replies")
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
                except json.JSONDecodeError:
                    pass
            history.append(
                HistoryMessage(
                    role=row.role,
                    content=row.content,
                    sources=sources,
                    quick_replies=quick_replies,
                ),
            )
        return history