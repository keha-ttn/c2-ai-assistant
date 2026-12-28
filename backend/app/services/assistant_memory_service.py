"""Load, persist, and summarize assistant conversation memory."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.assistant.gemini_client import GeminiClient
from app.assistant.prompts import SUMMARIZE_PROMPT
from app.core.config import Settings, get_settings
from app.repositories.assistant_repository import AssistantRepository


class AssistantMemoryService:
    """Conversation memory separate from tickets and RAG."""

    def __init__(
        self,
        db: Session,
        settings: Settings | None = None,
        gemini: GeminiClient | None = None,
    ) -> None:
        self._db = db
        self._settings = settings or get_settings()
        self._repo = AssistantRepository(db)
        self._gemini = gemini

    def ensure_session(self, user_id: int, session_id: str | None) -> str:
        sid = session_id or str(uuid.uuid4())
        row = self._repo.get_session(sid)
        if row is None:
            self._repo.create_session(sid, user_id)
        elif row.user_id != user_id:
            msg = "Session does not belong to this user"
            raise ValueError(msg)
        return sid

    def load_context(
        self,
        session_id: str,
    ) -> tuple[str, list[dict[str, str]], dict[str, Any] | None]:
        session = self._repo.get_session(session_id)
        if session is None:
            return "", [], None
        limit = self._settings.assistant_max_recent_messages
        messages = self._repo.list_messages(session_id, limit=limit)
        recent = [{"role": m.role, "content": m.content} for m in messages]
        pending: dict[str, Any] | None = None
        if session.pending_action:
            pending = json.loads(session.pending_action)
        return session.summary or "", recent, pending

    def append_turn(
        self,
        session_id: str,
        user_message: str,
        assistant_reply: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._repo.add_message(session_id, "user", user_message)
        meta_str = json.dumps(metadata) if metadata else None
        self._repo.add_message(session_id, "assistant", assistant_reply, meta_str)

    def maybe_summarize(self, session_id: str) -> None:
        if self._gemini is None:
            return
        threshold = self._settings.assistant_summarize_after_messages
        total = self._repo.count_messages(session_id)
        if total < threshold:
            return
        messages = self._repo.list_messages(session_id, limit=threshold)
        history = "\n".join(f"{m.role}: {m.content}" for m in messages)
        summary = self._gemini.generate(
            SUMMARIZE_PROMPT.format(history=history),
        )
        session = self._repo.get_session(session_id)
        if session is not None:
            self._repo.update_session_fields(session, summary=summary)
        # Prune oldest messages beyond recent window (keep DB bounded for assessment)
        keep = self._settings.assistant_max_recent_messages
        all_messages = self._repo.list_messages(session_id)
        if len(all_messages) > keep + 4:
            to_delete = all_messages[: len(all_messages) - keep]
            for message in to_delete:
                self._db.delete(message)
            self._db.flush()