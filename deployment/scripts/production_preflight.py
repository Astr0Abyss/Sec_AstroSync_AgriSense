"""Sanitized production database preflight.

This script deliberately emits only booleans, counts, and migration revision
identifiers. Connection strings, hosts, users, database names, and provider
credentials are never printed.
"""

from __future__ import annotations

import json
import os
from typing import Any

import psycopg
from sqlalchemy.engine import URL, make_url


def _normalized_host(url: URL) -> str:
    return (url.host or "").lower().replace("-pooler.", ".")


def _inspect_database(variable: str) -> tuple[Any, ...]:
    connection = psycopg.connect(os.environ[variable], connect_timeout=10)
    try:
        return connection.execute(
            """
            SELECT
                current_database(),
                current_user,
                current_setting('neon.branch_id', true),
                current_setting('neon.project_id', true),
                (
                    SELECT count(*)
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                ),
                (
                    SELECT string_agg(version_num, ',' ORDER BY version_num)
                    FROM alembic_version
                )
            """
        ).fetchone()
    finally:
        connection.close()


def main() -> None:
    runtime = make_url(os.environ["DATABASE_URL"])
    direct = make_url(os.environ["DATABASE_URL_DIRECT"])
    runtime_result = _inspect_database("DATABASE_URL")
    direct_result = _inspect_database("DATABASE_URL_DIRECT")

    result = {
        "app_env_production": os.environ.get("APP_ENV") == "production",
        "runtime_connected": True,
        "direct_connected": True,
        "runtime_is_neon_pooler": (runtime.host or "").lower().endswith(".neon.tech")
        and "-pooler." in (runtime.host or "").lower(),
        "direct_is_neon_non_pooler": (direct.host or "").lower().endswith(".neon.tech")
        and "-pooler." not in (direct.host or "").lower(),
        "url_targets_match": (
            _normalized_host(runtime) == _normalized_host(direct)
            and runtime.database == direct.database
            and runtime.username == direct.username
        ),
        "connected_identities_match": runtime_result[:4] == direct_result[:4],
        "public_table_count": runtime_result[4],
        "alembic_revisions": (runtime_result[5] or "").split(","),
    }
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
