from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

request_id_context: ContextVar[str] = ContextVar("request_id", default="unavailable")

_DATABASE_URL = re.compile(r"(?i)\bpostgres(?:ql)?(?:\+[a-z0-9_]+)?://[^\s\"']+")
_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b(authorization|api[_-]?key|token|password|secret)\b(\s*[:=]\s*)\S+"
)


def redact_sensitive_text(value: str) -> str:
    value = _DATABASE_URL.sub("<redacted-database-url>", value)
    return _SECRET_ASSIGNMENT.sub(r"\1\2<redacted>", value)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": redact_sensitive_text(record.getMessage()),
            "request_id": request_id_context.get(),
        }
        for field in ("method", "path", "status_code", "duration_ms", "error_type"):
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        return json.dumps(payload, separators=(",", ":"), ensure_ascii=False)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
    # HTTP client INFO messages contain full provider URLs and query strings,
    # including farm coordinates. Provider adapters emit sanitized events.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
