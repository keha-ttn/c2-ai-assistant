"""Integration tests for assistant chat endpoint."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from tests.conftest import auth_headers

from app.api.deps import get_db
from app.main import create_app


class FakeGemini:
    """Deterministic Gemini stand-in for tests."""

    def generate(self, prompt: str, *, system_instruction: str | None = None) -> str:
        if "Knowledge excerpts" in prompt:
            return "Per our SLA policy, P1 Critical means a 30 minute response target."
        return "The ticket status is Open."


def _patch_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    from app.core.config import get_settings

    get_settings.cache_clear()
    fake = FakeGemini()
    from app.services import assistant_chat_service as chat_module

    original_init = chat_module.AssistantChatService.__init__

    def _init(self, db, *, gemini=None, tools_enabled=True):  # noqa: ANN001
        original_init(self, db, gemini=fake, tools_enabled=tools_enabled)

    monkeypatch.setattr(chat_module.AssistantChatService, "__init__", _init)


@pytest.fixture
def assistant_client(
    migrated_engine,
    monkeypatch: pytest.MonkeyPatch,
) -> TestClient:
    _patch_gemini(monkeypatch)
    SessionLocal = sessionmaker(bind=migrated_engine, autoflush=False, autocommit=False)

    def override_get_db():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    application = create_app()
    application.dependency_overrides[get_db] = override_get_db
    with TestClient(application) as client:
        yield client
    application.dependency_overrides.clear()
    from app.core.config import get_settings

    get_settings.cache_clear()


@pytest.fixture
def assistant_with_rag(
    migrated_engine,
    seed_users,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
):
    chroma = tmp_path / "chroma"
    kb = tmp_path / "kb"
    kb.mkdir()
    (kb / "02_priority_and_sla.md").write_text(
        "# Priority and SLA\n\nP1 Critical: 30 minutes initial response.\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("CHROMA_PATH", str(chroma))
    monkeypatch.setenv("RAG_KNOWLEDGE_BASE_PATH", str(kb))
    _patch_gemini(monkeypatch)
    from app.rag.ingest import ingest_knowledge_base

    ingest_knowledge_base(force=True)

    SessionLocal = sessionmaker(bind=migrated_engine, autoflush=False, autocommit=False)

    def override_get_db():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    application = create_app()
    application.dependency_overrides[get_db] = override_get_db
    with TestClient(application) as client:
        yield client, seed_users[0]
    application.dependency_overrides.clear()
    from app.core.config import get_settings

    get_settings.cache_clear()


def test_assistant_rag_policy_question(assistant_with_rag) -> None:
    client, alice = assistant_with_rag
    response = client.post(
        "/api/v1/assistant/chat",
        json={"message": "What is the SLA for P1 Critical priority?"},
        headers=auth_headers(alice.id),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["session_id"]
    assert "30" in body["reply"] or "SLA" in body["reply"]


def test_assistant_abstains_when_vector_store_empty(
    assistant_client,
    seed_users,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "empty"))
    from app.core.config import get_settings

    get_settings.cache_clear()
    alice = seed_users[0]
    response = assistant_client.post(
        "/api/v1/assistant/chat",
        json={"message": "What is the quantum flux capacitor policy?"},
        headers=auth_headers(alice.id),
    )
    assert response.status_code == 200
    assert "knowledge base" in response.json()["reply"].lower()
    get_settings.cache_clear()


def test_assistant_list_sessions(assistant_with_rag) -> None:
    client, alice = assistant_with_rag
    client.post(
        "/api/v1/assistant/chat",
        json={"message": "Hello assistant"},
        headers=auth_headers(alice.id),
    )
    listed = client.get("/api/v1/assistant/sessions", headers=auth_headers(alice.id))
    assert listed.status_code == 200
    sessions = listed.json()["sessions"]
    assert len(sessions) >= 1
    assert sessions[0]["session_id"]


def test_assistant_session_history(assistant_with_rag) -> None:
    client, alice = assistant_with_rag
    chat = client.post(
        "/api/v1/assistant/chat",
        json={"message": "What is the SLA for P1 Critical priority?"},
        headers=auth_headers(alice.id),
    )
    assert chat.status_code == 200
    session_id = chat.json()["session_id"]
    history = client.get(
        f"/api/v1/assistant/sessions/{session_id}/messages",
        headers=auth_headers(alice.id),
    )
    assert history.status_code == 200
    messages = history.json()["messages"]
    assert len(messages) >= 2
    roles = {m["role"] for m in messages}
    assert "user" in roles and "assistant" in roles


def test_assistant_tools_disabled(
    assistant_client,
    seed_users,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.api.v1.endpoints.assistant as assistant_endpoint
    from app.services import assistant_chat_service as chat_module

    _orig = chat_module.AssistantChatService

    class DisabledToolsService(_orig):
        def __init__(self, db, *, gemini=None, tools_enabled=True):  # noqa: ANN001
            super().__init__(db, gemini=FakeGemini(), tools_enabled=False)

    monkeypatch.setattr(chat_module, "AssistantChatService", DisabledToolsService)
    monkeypatch.setattr(
        assistant_endpoint,
        "AssistantChatService",
        DisabledToolsService,
    )
    alice = seed_users[0]
    response = assistant_client.post(
        "/api/v1/assistant/chat",
        json={"message": "What is the status of ticket #99?"},
        headers=auth_headers(alice.id),
    )
    assert response.status_code == 200
    reply = response.json()["reply"].lower()
    assert "unavailable" in reply or "cannot" in reply