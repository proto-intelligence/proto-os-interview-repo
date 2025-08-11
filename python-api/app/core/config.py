# app/core/config.py
from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    # API Settings
    PROJECT_NAME: str = "FastAPI App"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = False
    LOG_LEVEL: str | None = None

    # Environment
    ENVIRONMENT: str = "local"

    # Database
    DATABASE_URL: str | None = None

    # Security
    SECRET_KEY: str | None = None

    # OpenRouter
    OPENROUTER_API_KEY: str | None = None

    model_config = ConfigDict(env_file=".env", case_sensitive=True)


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
