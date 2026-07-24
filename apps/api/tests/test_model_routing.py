from __future__ import annotations

import pytest

from agrisense_api.agent.model_routing import (
    AllModelProvidersFailed,
    IntakeExtraction,
    ModelRouter,
    ModelTask,
)
from tests.support.tier0 import ScriptedModelProvider, retryable_timeout


async def test_provider_timeout_uses_configured_fallback() -> None:
    primary = ScriptedModelProvider("primary", fail=retryable_timeout())
    fallback = ScriptedModelProvider("fallback")
    router = ModelRouter(
        providers={"primary": primary, "fallback": fallback},
        intake_provider="primary",
        final_provider="primary",
        fallback_provider="fallback",
        timeout_seconds=1,
        max_attempts=1,
    )

    result, metadata = await router.generate(
        task=ModelTask.INTAKE,
        prompt="Extract only explicit fields.",
        output_type=IntakeExtraction,
    )

    assert result.intake.model_dump(exclude_none=True) == {}
    assert metadata.provider == "fallback"
    assert metadata.model == "fallback-test-model"
    assert metadata.fallback_reason == "model_timeout"
    assert primary.calls == ["IntakeExtraction"]
    assert fallback.calls == ["IntakeExtraction"]


async def test_all_provider_failure_raises_one_sanitized_error() -> None:
    primary = ScriptedModelProvider("primary", fail=retryable_timeout())
    fallback = ScriptedModelProvider("fallback", fail=retryable_timeout())
    router = ModelRouter(
        providers={"primary": primary, "fallback": fallback},
        intake_provider="primary",
        final_provider="primary",
        fallback_provider="fallback",
        timeout_seconds=1,
        max_attempts=1,
    )

    with pytest.raises(AllModelProvidersFailed) as exc_info:
        await router.generate(
            task=ModelTask.INTAKE,
            prompt="Extract only explicit fields.",
            output_type=IntakeExtraction,
        )

    assert exc_info.value.safe_message
    assert "key" not in exc_info.value.safe_message.casefold()
