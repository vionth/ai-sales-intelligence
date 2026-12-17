from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str
    jwt_secret: str = Field(min_length=32)
    jwt_expire_minutes: int = 60
    # A separate, read-only database user that runs the AI assistant's queries.
    ai_database_url: str
    anthropic_api_key: str | None = None
    llm_model: str = "claude-opus-5-5"


@lru_cache
def get_settings() -> Settings:
    return Settings()
