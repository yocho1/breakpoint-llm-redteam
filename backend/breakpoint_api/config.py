"""Application settings, read from environment variables (and an optional .env file)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ProviderName = Literal["demo", "anthropic", "openai", "openrouter", "ollama"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./breakpoint.db"
    cors_origins: str = "http://localhost:3000"
    log_level: str = "INFO"
    allow_private_targets: bool = False
    # Only trust X-Forwarded-For behind a proxy you control (Render); otherwise clients could spoof it.
    trust_proxy_headers: bool = False
    run_rate_limit_per_minute: int = Field(default=5, ge=1)
    chat_rate_limit_per_minute: int = Field(default=30, ge=1)
    max_concurrent_runs: int = Field(default=2, ge=1, le=8)
    target_timeout_seconds: float = Field(default=20.0, gt=0, le=60)

    llm_provider: ProviderName = "demo"
    llm_model: str = ""
    # Optional: grade with a different model on the same provider, so a model never judges itself.
    llm_judge_model: str = ""
    anthropic_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    openrouter_api_key: SecretStr | None = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    ollama_base_url: str = "http://localhost:11434"
    llm_price_input_per_mtok: float | None = None
    llm_price_output_per_mtok: float | None = None

    @field_validator("database_url")
    @classmethod
    def _normalise_db_url(cls, value: str) -> str:
        # Render and Heroku hand out postgres:// URLs; SQLAlchemy + psycopg 3 needs an explicit driver.
        if value.startswith("postgres://"):
            value = "postgresql://" + value.removeprefix("postgres://")
        if value.startswith("postgresql://"):
            value = "postgresql+psycopg://" + value.removeprefix("postgresql://")
        return value

    @field_validator("llm_price_input_per_mtok", "llm_price_output_per_mtok", mode="before")
    @classmethod
    def _empty_is_none(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("anthropic_api_key", "openai_api_key", "openrouter_api_key", mode="before")
    @classmethod
    def _empty_key_is_none(cls, value: object) -> object:
        return None if value == "" else value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
