from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    # CORS_ALLOWED_ORIGINS is deliberately a human-friendly comma-separated list,
    # not JSON. Disable pydantic-settings' automatic complex-value JSON parsing.
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        enable_decoding=False,
        populate_by_name=True,
    )
    app_env: str = Field(default="development", validation_alias="APP_ENV")
    # Avoid the generic DEBUG environment variable, which is often set by shells/tooling.
    debug: bool = Field(default=False, validation_alias="ARAN_DEBUG")
    api_v1_prefix: str = Field(default="/api/v1", validation_alias="API_V1_PREFIX")
    database_url: str = Field(default="postgresql+psycopg://aran_app:change-me@localhost:5432/aran_ai", validation_alias="DATABASE_URL")
    cors_allowed_origins: tuple[str, ...] = Field(default=("http://localhost:5173", "http://127.0.0.1:5173"), validation_alias="CORS_ALLOWED_ORIGINS")
    max_request_bytes: int = Field(default=1_048_576, ge=1_024, le=10_485_760, validation_alias="MAX_REQUEST_BYTES")

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: str | tuple[str, ...] | list[str]) -> tuple[str, ...]:
        origins = tuple(origin.strip().rstrip("/") for origin in (value.split(",") if isinstance(value, str) else value) if origin.strip())
        if not origins or "*" in origins:
            raise ValueError("CORS origins must be explicit and cannot contain '*'.")
        return origins

    @field_validator("api_v1_prefix")
    @classmethod
    def validate_prefix(cls, value: str) -> str:
        if not value.startswith("/") or value == "/":
            raise ValueError("API_V1_PREFIX must begin with '/' and cannot be '/'.")
        return value.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
