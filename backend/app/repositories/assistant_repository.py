"""Persistence for assistant sessions and messages."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.assistant_message import AssistantMessage
from app.models.assistant_session import AssistantSession


class AssistantRepository:
    """CRUD for conversation memory."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_session(self, session_id: str) -> AssistantSession | None:
        return self._db.get(AssistantSession, session_id)

    def list_sessions_for_user(
        self,
        user_id: int,
        *,
        limit: int = 20,
    ) -> list[AssistantSession]:
        stmt = (
            select(AssistantSession)
            .where(AssistantSession.user_id == user_id)
            .order_by(AssistantSession.updated_at.desc())
            .limit(limit)
        )
        return list(self._db.scalars(stmt).all())

    def get_latest_message_preview(self, session_id: str) -> str | None:
        stmt = (
            select(AssistantMessage.content)
            .where(AssistantMessage.session_id == session_id)
            .order_by(AssistantMessage.id.desc())
            .limit(1)
        )
        row = self._db.scalar(stmt)
        return str(row) if row is not None else None

    def create_session(self, session_id: str, user_id: int) -> AssistantSession:
        row = AssistantSession(id=session_id, user_id=user_id)
        self._db.add(row)
        self._db.flush()
        return row

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata_json: str | None = None,
    ) -> AssistantMessage:
        message = AssistantMessage(
            session_id=session_id,
            role=role,
            content=content,
            metadata_json=metadata_json,
        )
        self._db.add(message)
        self._db.flush()
        return message

    def list_messages(
        self,
        session_id: str,
        *,
        limit: int | None = None,
    ) -> list[AssistantMessage]:
        stmt = (
            select(AssistantMessage)
            .where(AssistantMessage.session_id == session_id)
            .order_by(AssistantMessage.id.asc())
        )
        if limit is not None:
            subq = (
                select(AssistantMessage.id)
                .where(AssistantMessage.session_id == session_id)
                .order_by(AssistantMessage.id.desc())
                .limit(limit)
                .subquery()
            )
            stmt = (
                select(AssistantMessage)
                .where(AssistantMessage.id.in_(select(subq.c.id)))
                .order_by(AssistantMessage.id.asc())
            )
        return list(self._db.scalars(stmt).all())

    def count_messages(self, session_id: str) -> int:
        stmt = (
            select(func.count())
            .select_from(AssistantMessage)
            .where(AssistantMessage.session_id == session_id)
        )
        return int(self._db.scalar(stmt) or 0)

    def update_session_fields(
        self,
        session: AssistantSession,
        *,
        summary: str | None = None,
        pending_action: str | None = None,
        clear_pending: bool = False,
    ) -> AssistantSession:
        if summary is not None:
            session.summary = summary
        if clear_pending:
            session.pending_action = None
        elif pending_action is not None:
            session.pending_action = pending_action
        self._db.flush()
        return session