"""Application configuration using Pydantic settings"""

from typing import List, Union

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings — values are read from the environment / .env file."""

    # -------------------------------------------------------------------------
    # App
    # -------------------------------------------------------------------------
    APP_NAME: str = "AI Lead Generation SaaS"
    DEBUG: bool = True

    # -------------------------------------------------------------------------
    # CORS
    # Accepts either a JSON list  ─ '["http://localhost:3000"]'
    # or a comma-separated string ─ 'http://localhost:3000,http://localhost:3001'
    # -------------------------------------------------------------------------
    CORS_ORIGINS: Union[str, List[str]] = [
        "http://localhost:3000",
        "http://localhost:3001",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json  # noqa: PLC0415

                return json.loads(stripped)
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return value

    # -------------------------------------------------------------------------
    # Database (Supabase)
    # -------------------------------------------------------------------------
    SUPABASE_URL: str = ""
    SUPABASE_KEY: str = ""                  # anon / public key
    SUPABASE_SERVICE_ROLE_KEY: str = ""     # service-role key (server-side only)

    # -------------------------------------------------------------------------
    # Redis
    # -------------------------------------------------------------------------
    REDIS_URL: str = "redis://localhost:6379/0"

    # -------------------------------------------------------------------------
    # OpenAI / Compatible LLM (DeepSeek, Groq, Gemini, OpenRouter)
    # -------------------------------------------------------------------------
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    # -------------------------------------------------------------------------
    # JWT (Req 1.2, 1.3)
    # -------------------------------------------------------------------------
    JWT_SECRET_KEY: str = "change-this-secret-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 30        # Token expires after 30 minutes

    # -------------------------------------------------------------------------
    # Celery
    # -------------------------------------------------------------------------
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"

    # -------------------------------------------------------------------------
    # Monitoring & Alerting (Req 26.1–26.7)
    # -------------------------------------------------------------------------
    ENVIRONMENT: str = "development"
    SENTRY_DSN: str = ""
    SLACK_WEBHOOK_URL: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
