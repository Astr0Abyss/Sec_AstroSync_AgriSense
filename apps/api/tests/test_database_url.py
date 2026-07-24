from __future__ import annotations

import pytest

from agrisense_api.db.session import DatabaseConfigurationError, normalize_database_url


def test_plain_postgresql_url_uses_psycopg_and_preserves_neon_options() -> None:
    raw_url = (
        "postgresql://farmer:p%40ss@db.example.invalid/agrisense"
        "?sslmode=require&channel_binding=require"
    )

    normalized = normalize_database_url(raw_url)

    assert normalized.drivername == "postgresql+psycopg"
    assert normalized.query["sslmode"] == "require"
    assert normalized.query["channel_binding"] == "require"
    assert normalized.username == "farmer"
    assert normalized.password == "p@ss"
    assert "p@ss" not in str(normalized)
    assert "p%40ss" not in str(normalized)


def test_postgres_legacy_scheme_is_normalized() -> None:
    normalized = normalize_database_url("postgres://user:password@db.example.invalid/name")

    assert normalized.drivername == "postgresql+psycopg"


def test_existing_psycopg_scheme_is_unchanged() -> None:
    normalized = normalize_database_url(
        "postgresql+psycopg://user:password@db.example.invalid/name"
    )

    assert normalized.drivername == "postgresql+psycopg"


@pytest.mark.parametrize(
    "raw_url",
    [
        "sqlite:///local.db",
        "postgresql+asyncpg://user:password@db.example.invalid/name",
        "not a database URL",
    ],
)
def test_unsupported_or_invalid_urls_fail_without_echoing_value(raw_url: str) -> None:
    with pytest.raises(DatabaseConfigurationError) as caught:
        normalize_database_url(raw_url)

    assert raw_url not in str(caught.value)
    assert "password" not in str(caught.value)
