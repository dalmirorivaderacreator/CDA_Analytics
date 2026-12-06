"""Application settings (Pydantic Settings, read from env / .env)."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "CDA SaaS - Cognitive Decision Architecture"
    app_version: str = "0.1.0"

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    # Deterministic responses: keep temperature within 0.1 - 0.2.
    groq_temperature: float = Field(default=0.1, ge=0.0, le=0.2)
    groq_timeout_seconds: float = 60.0
    groq_max_retries: int = Field(default=2, ge=0, le=5)

    db_url: str = "sqlite+aiosqlite:///./cda.db"
    cors_origins: list[str] = ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
