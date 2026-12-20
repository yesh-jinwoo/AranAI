from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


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
        hide_input_in_errors=True,
    )
    app_env: str = Field(default="development", validation_alias="APP_ENV")
    # Avoid the generic DEBUG environment variable, which is often set by shells/tooling.
    debug: bool = Field(default=False, validation_alias="ARAN_DEBUG")
    api_v1_prefix: str = Field(default="/api/v1", validation_alias="API_V1_PREFIX")
    database_url: str = Field(default="postgresql+psycopg://aran_app:change-me@localhost:5432/aran_ai", validation_alias="DATABASE_URL", repr=False)
    cors_allowed_origins: tuple[str, ...] = Field(default=("http://localhost:5173", "http://127.0.0.1:5173"), validation_alias="CORS_ALLOWED_ORIGINS")
    upload_bytes: int = Field(default=5*1024*1024, ge=1024, le=10*1024*1024, validation_alias='UPLOAD_BYTES')
    max_request_bytes: int = Field(default=1_048_576, ge=1_024, le=10_485_760, validation_alias="MAX_REQUEST_BYTES")

    llm_enabled: bool = False
    ollama_url: str = "http://ollama:11434"
    ollama_model: str = Field(default="qwen3:4b-instruct", pattern=r"^[a-z0-9][a-z0-9_.-]*:[a-z0-9_.-]+$")
    llm_context: int = Field(default=2048, ge=1024, le=4096)
    llm_max_tokens: int = Field(default=240, ge=64, le=512)
    llm_memory_turns: int = Field(default=4, ge=4, le=8)
    llm_memory_tokens: int = Field(default=512, ge=128, le=1536)
    llm_threads: int = Field(default=4, ge=1, le=8)
    llm_keep_alive_seconds: int = Field(default=600, ge=0, le=1800)
    llm_timeout: int = Field(default=45, ge=1, le=120)
    llm_concurrency: int = Field(default=1, ge=1, le=2)

    @field_validator("app_env")
    @classmethod
    def environment(cls, value: str) -> str:
        name = value.strip().lower()
        if name not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test or production")
        return name

    @model_validator(mode="after")
    def production_settings(self):
        if self.app_env != "production":
            return self
        if self.debug:
            raise ValueError("Disable ARAN_DEBUG in production")
        for origin in self.cors_allowed_origins:
            parts = urlsplit(origin)
            if (
                parts.scheme != "https" or not parts.hostname or "*" in origin
                or parts.username is not None or parts.port == 0
                or origin != "https://" + parts.netloc
                or any(c.isspace() or c == "\\" for c in origin)
            ):
                raise ValueError("Production requires explicit HTTPS origins")
        try:
            db = make_url(self.database_url)
            valid = (
                db.drivername == "postgresql+psycopg" and db.host and db.database
                and db.username and db.password and db.password != "change-me"
            )
        except (ArgumentError, ValueError):
            valid = False
        if not valid:
            raise ValueError("Configure a PostgreSQL database and credentials for production")
        return self

    @field_validator("ollama_url")
    @classmethod
    def local_provider(cls, value):
        url = urlsplit(value)
        if (url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1", "::1", "ollama", "host.docker.internal"}
                or url.username is not None or url.password is not None or url.path not in {"", "/"}
                or url.query or url.fragment or url.port == 0):
            raise ValueError("Choose a local Ollama service address")
        return value

    @field_validator("ollama_model")
    @classmethod
    def local_model(cls, value):
        if "cloud" in value:
            raise ValueError("Choose a local model")
        return value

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
