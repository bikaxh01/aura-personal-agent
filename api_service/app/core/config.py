import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_LLM_BASE_URL = "https://api.tokenfactory.eu-south1.nebius.com/v1/"

Environment = Literal["development", "testing", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        validate_by_name=True,
    )

    # Application
    app_name: str = "Aura Personal Agent API"
    app_version: str = "0.1.0"
    environment: Environment = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Server
    host: str = "0.0.0.0"
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: LogLevel = "INFO"
    log_dir: Path = BASE_DIR / "logs"

    # Comma-separated values or a JSON array. NoDecode lets us support both.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:5173",
        ]
    )

    # Database. `DATABSE_URL` is accepted as a fallback for the existing env name.
    database_url: str = Field(
        default="sqlite+aiosqlite:///./aura.db",
        validation_alias=AliasChoices("DATABASE_URL", "DATABSE_URL"),
    )

    # LLM provider (OpenAI-compatible endpoint)
    llm_base_url: str = DEFAULT_LLM_BASE_URL
    llm_api_key: SecretStr | None = None

    @field_validator("environment", mode="before")
    @classmethod
    def normalize_environment(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if not isinstance(value, str):
            return value

        stripped = value.strip()
        if not stripped:
            return []
        if stripped.startswith("["):
            return json.loads(stripped)
        return [origin.strip() for origin in stripped.split(",") if origin.strip()]

    @field_validator("llm_base_url", mode="before")
    @classmethod
    def strip_llm_base_url(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("llm_api_key", mode="before")
    @classmethod
    def empty_llm_api_key_is_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
