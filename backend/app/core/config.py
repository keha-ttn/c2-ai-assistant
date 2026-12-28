"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the FastAPI application."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="Support Ticket API", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    database_url: str = Field(
        default="sqlite:///./data/tickets.db",
        alias="DATABASE_URL",
    )
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"],
        alias="CORS_ORIGINS",
    )
    api_v1_prefix: str = Field(default="/api/v1", alias="API_V1_PREFIX")

    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", alias="GEMINI_MODEL")
    chroma_path: str = Field(default="../data/chroma", alias="CHROMA_PATH")
    rag_knowledge_base_path: str = Field(
        default="../data/support_assistant_rag_knowledge_base",
        alias="RAG_KNOWLEDGE_BASE_PATH",
    )
    embedding_model: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        alias="EMBEDDING_MODEL",
    )
    rag_top_k: int = Field(default=4, alias="RAG_TOP_K")
    rag_max_distance: float = Field(default=1.2, alias="RAG_MAX_DISTANCE")
    assistant_max_recent_messages: int = Field(
        default=16,
        alias="ASSISTANT_MAX_RECENT_MESSAGES",
    )
    assistant_summarize_after_messages: int = Field(
        default=24,
        alias="ASSISTANT_SUMMARIZE_AFTER_MESSAGES",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        """Accept comma-separated CORS origins from environment strings."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("app_env")
    @classmethod
    def validate_app_env(cls, value: str) -> str:
        """Restrict app environment to known values."""
        allowed = {"development", "production", "test"}
        if value not in allowed:
            msg = f"APP_ENV must be one of {sorted(allowed)}"
            raise ValueError(msg)
        return value


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
