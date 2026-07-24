from __future__ import annotations

from enum import StrEnum
from typing import Any


class EngineErrorCode(StrEnum):
    MISSING_DATA = "missing_structured_data"
    INCOMPATIBLE_UNIT = "incompatible_unit"
    INCOMPATIBLE_SEASON = "incompatible_season"
    INVALID_INPUT = "invalid_input"
    INSUFFICIENT_CANDIDATES = "insufficient_candidates"


class DeterministicEngineError(ValueError):
    """Safe deterministic-engine failure without connection or provider details."""

    def __init__(
        self,
        *,
        code: EngineErrorCode,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.safe_message = message
        self.details = details or {}
