"""
Application settings.

Values are read from environment variables (or a ``.env`` file via
python-dotenv). Pydantic-settings validates types at startup so
misconfiguration fails fast rather than at the first API call.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings object. One instance lives in the DI container."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------
    # App
    # ------------------------------------------------------------------
    APP_ENV: str = Field(default="development")
    DEBUG: bool = Field(default=False)

    # ------------------------------------------------------------------
    # OpenRouter
    # ------------------------------------------------------------------
    OPENROUTER_API_KEY: str = Field(
        default="",
        description="API key for OpenRouter — required for LLM features.",
    )
    OPENROUTER_DEFAULT_MODEL: str = Field(
        default="openai/gpt-4o-mini",
        description="Fallback model used when the caller does not specify one.",
    )
    OPENROUTER_TIMEOUT: float = Field(
        default=60.0,
        description="HTTP timeout in seconds for OpenRouter requests.",
    )

    # ------------------------------------------------------------------
    # Database (commented out until needed)
    # ------------------------------------------------------------------
    # SQLALCHEMY_DATABASE_URI: str = Field(default="")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached settings singleton."""
    return Settings()