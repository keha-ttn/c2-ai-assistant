"""Assistant chat API schemas."""

from typing import Any

from pydantic import BaseModel, Field


class AssistantChatRequest(BaseModel):
    """Incoming chat message."""

    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=36)


class AssistantQuickReply(BaseModel):
    """Tap/click choice shown under an assistant message."""

    label: str = Field(min_length=1, max_length=120)
    message: str = Field(min_length=1, max_length=500)


class AssistantChatResponse(BaseModel):
    """Assistant reply with session continuity."""

    session_id: str
    reply: str
    sources: list[str] = Field(default_factory=list)
    quick_replies: list[AssistantQuickReply] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AssistantHistoryMessage(BaseModel):
    """A single message in a stored session."""

    role: str
    content: str
    sources: list[str] = Field(default_factory=list)
    quick_replies: list[AssistantQuickReply] = Field(default_factory=list)


class AssistantHistoryResponse(BaseModel):
    """Full message list for one session."""

    session_id: str
    messages: list[AssistantHistoryMessage]


class AssistantSessionSummary(BaseModel):
    """One conversation for the logged-in demo user."""

    session_id: str
    updated_at: str
    preview: str | None = None
    message_count: int = 0


class AssistantSessionListResponse(BaseModel):
    """All assistant sessions stored for this user in the database."""

    sessions: list[AssistantSessionSummary]