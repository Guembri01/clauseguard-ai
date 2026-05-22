from __future__ import annotations
"""Application configuration using pydantic-settings.

All settings are loaded from environment variables or a .env file.
"""


from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # -------------------------------------------------------------------------
    # Application
    # -------------------------------------------------------------------------
    APP_NAME: str = "ClauseGuard AI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "production"

    # -------------------------------------------------------------------------
    # Security / JWT
    # -------------------------------------------------------------------------
    SECRET_KEY: str = Field(..., description="Random 32-byte hex secret for JWT signing")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        weak = {"change-me-in-production", "change-me-before-production", "secret", ""}
        if v.lower() in weak or len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 chars and not a known weak default")
        return v
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # -------------------------------------------------------------------------
    # Database
    # -------------------------------------------------------------------------
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://clauseguard:clauseguard@localhost:5432/clauseguard",
        description="PostgreSQL async connection URL",
    )

    # -------------------------------------------------------------------------
    # Redis
    # -------------------------------------------------------------------------
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL used by Celery broker and cache",
    )

    # -------------------------------------------------------------------------
    # Azure Document Intelligence (Form Recognizer)
    # -------------------------------------------------------------------------
    AZURE_DOC_INTELLIGENCE_ENDPOINT: str = Field(
        default="https://bilelapi.cognitiveservices.azure.com/",
        description="Azure Document Intelligence endpoint URL",
    )
    AZURE_DOC_INTELLIGENCE_KEY: str = Field(
        default="",
        description="Azure Document Intelligence API key",
    )

    # -------------------------------------------------------------------------
    # Azure Blob Storage
    # -------------------------------------------------------------------------
    AZURE_STORAGE_CONNECTION_STRING: str = Field(
        default="",
        description="Azure Storage account connection string",
    )
    AZURE_BLOB_CONTAINER: str = Field(
        default="clauseguard-contracts",
        description="Azure Blob container name for contract documents",
    )

    # -------------------------------------------------------------------------
    # OpenAI
    # -------------------------------------------------------------------------
    OPENAI_API_KEY: str = Field(default="", description="OpenAI API key")
    OPENAI_MODEL: str = Field(
        default="gpt-4.1-nano-2025-04-14",
        description="OpenAI model identifier for compliance analysis",
    )

    # -------------------------------------------------------------------------
    # DeepInfra (Whisper v3 Large)
    # -------------------------------------------------------------------------
    DEEPINFRA_API_KEY: str = Field(default="", description="DeepInfra API key for Whisper")
    DEEPINFRA_WHISPER_URL: str = (
        "https://api.deepinfra.com/v1/inference/openai/whisper-large-v3"
    )

    # -------------------------------------------------------------------------
    # Qdrant (replaces Pinecone)
    # -------------------------------------------------------------------------
    QDRANT_URL: str = Field(default="http://localhost:6333", description="Qdrant server URL")
    QDRANT_COLLECTION: str = Field(default="clause_embeddings", description="Qdrant collection name")
    QDRANT_VECTOR_SIZE: int = Field(default=1536, description="Embedding dimension (text-embedding-3-small)")

    # -------------------------------------------------------------------------
    # Pinecone (deprecated — kept for env compatibility)
    # -------------------------------------------------------------------------
    PINECONE_API_KEY: str = Field(default="", description="Pinecone API key (unused)")
    PINECONE_ENVIRONMENT: str = Field(default="", description="Pinecone environment (unused)")
    PINECONE_INDEX_NAME: str = Field(default="", description="Pinecone index (unused)")

    # -------------------------------------------------------------------------
    # SendGrid
    # -------------------------------------------------------------------------
    SENDGRID_API_KEY: str = Field(default="", description="SendGrid API key for email delivery")
    EMAIL_FROM: str = Field(default="noreply@clauseguard.ai", description="Sender email address")

    # -------------------------------------------------------------------------
    # Stripe
    # -------------------------------------------------------------------------
    STRIPE_SECRET_KEY: str = Field(default="", description="Stripe secret key")
    STRIPE_WEBHOOK_SECRET: str = Field(default="", description="Stripe webhook signing secret")

    # -------------------------------------------------------------------------
    # CORS
    # -------------------------------------------------------------------------
    # Stored as a raw string to sidestep pydantic-settings v2's automatic
    # JSON-decode of List[str] env values. Access the parsed list via
    # `settings.cors_origins_list`.
    CORS_ORIGINS: str = Field(
        default="http://localhost:4200,http://localhost:4201,http://localhost:3000",
        description="Allowed CORS origins — comma-separated string or JSON array",
    )
    RATE_LIMIT_PER_MINUTE: int = Field(default=60, description="Max requests per IP per minute")

    @property
    def cors_origins_list(self) -> List[str]:
        """Return CORS_ORIGINS as a parsed list. Accepts CSV or JSON array."""
        raw = (self.CORS_ORIGINS or "").strip()
        if not raw:
            return ["http://localhost:4200", "http://localhost:4201"]
        if raw.startswith("["):
            import json
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(s).strip() for s in parsed if str(s).strip()]
            except json.JSONDecodeError:
                pass
        return [origin.strip() for origin in raw.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()


settings = get_settings()
