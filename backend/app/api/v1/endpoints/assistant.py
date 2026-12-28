"""AI support assistant chat endpoint."""

from fastapi import APIRouter, HTTPException

from app.api.deps import DbSession, RequireUserId
from app.core.config import get_settings
from app.schemas.assistant import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantHistoryMessage,
    AssistantHistoryResponse,
    AssistantQuickReply,
    AssistantSessionListResponse,
    AssistantSessionSummary,
)
from app.services.assistant_chat_service import AssistantChatService
from app.services.assistant_history_service import AssistantHistoryService

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantChatResponse)
def assistant_chat(
    body: AssistantChatRequest,
    db: DbSession,
    user_id: RequireUserId,
) -> AssistantChatResponse:
    """Send a message to the support assistant (RAG + authorized ticket tools)."""
    settings = get_settings()
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=503,
            detail="Assistant is not configured (missing GEMINI_API_KEY).",
        )
    try:
        service = AssistantChatService(db)
        result = service.chat(user_id, body.message, body.session_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return AssistantChatResponse(
        session_id=result.session_id,
        reply=result.reply,
        sources=result.sources,
        quick_replies=[
            AssistantQuickReply(label=item["label"], message=item["message"])
            for item in result.quick_replies
        ],
        metadata=result.metadata,
    )


@router.get("/sessions", response_model=AssistantSessionListResponse)
def assistant_list_sessions(
    db: DbSession,
    user_id: RequireUserId,
) -> AssistantSessionListResponse:
    """List chat sessions for the current user (newest first, stored in DB)."""
    service = AssistantHistoryService(db)
    rows = service.list_sessions(user_id)
    return AssistantSessionListResponse(
        sessions=[
            AssistantSessionSummary(
                session_id=item.session_id,
                updated_at=item.updated_at,
                preview=item.preview,
                message_count=item.message_count,
            )
            for item in rows
        ],
    )


@router.get(
    "/sessions/{session_id}/messages",
    response_model=AssistantHistoryResponse,
)
def assistant_session_history(
    session_id: str,
    db: DbSession,
    user_id: RequireUserId,
) -> AssistantHistoryResponse:
    """Return stored chat turns for a session (same user as X-User-Id)."""
    service = AssistantHistoryService(db)
    try:
        messages = service.get_history(user_id, session_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return AssistantHistoryResponse(
        session_id=session_id,
        messages=[
            AssistantHistoryMessage(
                role=msg.role,
                content=msg.content,
                sources=msg.sources,
                quick_replies=[
                    AssistantQuickReply(label=q["label"], message=q["message"])
                    for q in msg.quick_replies
                ],
            )
            for msg in messages
        ],
    )