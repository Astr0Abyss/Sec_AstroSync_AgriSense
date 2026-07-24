from __future__ import annotations

import pytest
from pydantic import ValidationError

from agrisense_api.core.config import Settings


def test_external_secrets_are_optional() -> None:
    settings = Settings(
        app_env="test",
        database_url="",
        database_url_direct="",
        openai_api_key="",
        gemini_api_key="",
    )

    assert settings.database_url is None
    assert settings.database_url_direct is None
    assert settings.openai_api_key is None
    assert settings.openai_intake_model == "gpt-5-mini"
    assert settings.openai_primary_model == "gpt-5.6-luna"
    assert settings.openai_fallback_model == "gpt-5.6-terra"
    assert settings.gemini_api_key is None
    assert settings.gemini_intake_model == "gemini-3.5-flash"
    assert settings.agent_model_timeout_seconds == 15
    assert settings.agent_total_timeout_seconds == 75
    assert not hasattr(settings, "nvidia_api_key")


def test_settings_load_from_environment_without_env_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("CORS_ORIGINS", "https://one.example, https://two.example/")

    settings = Settings()

    assert settings.app_env == "test"
    assert settings.allowed_cors_origins == (
        "https://one.example",
        "https://two.example",
    )


def test_cors_origins_accept_json_string_list() -> None:
    settings = Settings(cors_origins='["https://one.example", "https://two.example/"]')

    assert settings.allowed_cors_origins == (
        "https://one.example",
        "https://two.example",
    )


def test_credentials_reject_wildcard_cors() -> None:
    with pytest.raises(ValidationError, match="Wildcard CORS"):
        Settings(cors_origins="*", cors_allow_credentials=True)


def test_database_pool_bounds_are_validated() -> None:
    with pytest.raises(ValidationError, match="DB_POOL_MIN_SIZE"):
        Settings(db_pool_min_size=3, db_pool_max_size=2)


def test_secret_repr_does_not_expose_value() -> None:
    secret = "postgresql://farmer:do-not-print@example.invalid/agrisense"
    settings = Settings(database_url=secret)

    assert secret not in repr(settings)
    assert "do-not-print" not in repr(settings)
