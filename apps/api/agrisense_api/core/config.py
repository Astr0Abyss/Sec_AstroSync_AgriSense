from __future__ import annotations

import json
from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed settings.

    Secret values stay wrapped in ``SecretStr`` and are optional so the
    liveness endpoint can start before external services are configured.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        env_prefix="",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "AgriSense AI"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    api_v1_prefix: str = "/api/v1"
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=3001, ge=1, le=65535)

    cors_origins: str = "http://localhost:3000"
    cors_allow_credentials: bool = False

    database_url: SecretStr | None = None
    database_url_direct: SecretStr | None = None
    db_pool_min_size: int = Field(default=1, ge=1, le=50)
    db_pool_max_size: int = Field(default=10, ge=1, le=100)
    db_pool_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    db_connect_timeout_seconds: int = Field(default=5, ge=1, le=30)
    db_pool_recycle_seconds: int = Field(default=300, ge=30, le=3600)
    readiness_timeout_seconds: float = Field(default=5.0, gt=0, le=30)

    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_primary_model: str = "gpt-5.6-sol"
    openai_embedding_model: str = "text-embedding-3-large"
    openai_embedding_dimensions: int = Field(default=1536, ge=1, le=3072)
    rag_ingestion_batch_size: int = Field(default=42, ge=1, le=2048)
    nvidia_api_key: SecretStr | None = None
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_model: str = "z-ai/glm-5.2"
    gemini_api_key: SecretStr | None = None
    gemini_backup_model: str = "gemini-3.5-flash"
    agent_intake_provider: Literal["openai", "nvidia", "gemini"] = "nvidia"
    agent_final_provider: Literal["openai", "nvidia", "gemini"] = "openai"
    agent_fallback_provider: Literal["openai", "nvidia", "gemini"] = "nvidia"
    agent_model_timeout_seconds: float = Field(default=30.0, gt=0, le=60)
    agent_model_max_attempts: int = Field(default=2, ge=1, le=2)
    agent_total_timeout_seconds: float = Field(default=120.0, gt=0, le=120)
    agent_max_graph_steps: int = Field(default=20, ge=14, le=30)
    agent_max_tool_calls: int = Field(default=10, ge=1, le=10)
    rag_min_similarity: float = Field(default=0.35, ge=-1, le=1)

    http_connect_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    http_read_timeout_seconds: float = Field(default=15.0, gt=0, le=60)
    provider_max_attempts: int = Field(default=2, ge=1, le=3)
    provider_retry_backoff_seconds: float = Field(default=0.5, ge=0, le=5)

    nominatim_base_url: str = "https://nominatim.openstreetmap.org"
    nominatim_user_agent: str = Field(
        default=("AgriSense-AI/0.1 (+https://github.com/Astr0Abyss/Sec_AstroSync_AgriSense)"),
        min_length=10,
        max_length=256,
    )
    nominatim_min_interval_seconds: float = Field(default=1.0, ge=0, le=10)
    nominatim_cache_ttl_seconds: int = Field(default=86400, ge=0, le=604800)
    nominatim_search_limit: int = Field(default=5, ge=1, le=10)

    open_meteo_base_url: str = "https://api.open-meteo.com"
    weather_stale_hours: int = Field(default=3, ge=1, le=24)

    @field_validator(
        "database_url",
        "database_url_direct",
        "openai_api_key",
        "nvidia_api_key",
        "gemini_api_key",
        mode="before",
    )
    @classmethod
    def blank_secret_is_unset(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("api_v1_prefix")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        normalized = "/" + value.strip().strip("/")
        if normalized != "/api/v1":
            raise ValueError("API_V1_PREFIX must remain /api/v1 in Phase 1")
        return normalized

    @model_validator(mode="after")
    def validate_database_pool(self) -> Self:
        if self.db_pool_min_size > self.db_pool_max_size:
            raise ValueError("DB_POOL_MIN_SIZE must not exceed DB_POOL_MAX_SIZE")
        origins = self.allowed_cors_origins
        if self.cors_allow_credentials and "*" in origins:
            raise ValueError("Wildcard CORS is unsafe when credentials are enabled")
        if self.openai_embedding_dimensions != 1536:
            raise ValueError("OPENAI_EMBEDDING_DIMENSIONS must remain 1536")
        if self.app_env != "test" and self.nominatim_min_interval_seconds < 1:
            raise ValueError("NOMINATIM_MIN_INTERVAL_SECONDS must be at least 1 outside tests")
        return self

    @property
    def allowed_cors_origins(self) -> tuple[str, ...]:
        raw = self.cors_origins.strip()
        if not raw:
            return ()

        if raw.startswith("["):
            try:
                decoded = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError("CORS_ORIGINS must be CSV or a JSON string list") from exc
            if not isinstance(decoded, list) or not all(isinstance(item, str) for item in decoded):
                raise ValueError("CORS_ORIGINS JSON must contain only strings")
            items = decoded
        else:
            items = raw.split(",")

        normalized = tuple(
            dict.fromkeys(item.strip().rstrip("/") for item in items if item.strip())
        )
        return normalized


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
