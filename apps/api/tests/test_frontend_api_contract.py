from __future__ import annotations

from agrisense_api.core.config import Settings
from agrisense_api.main import create_app


def test_agent_safe_output_openapi_exposes_typed_tier0_variants() -> None:
    app = create_app(Settings(app_env="test", database_url=None))
    schemas = app.openapi()["components"]["schemas"]
    safe_output = schemas["AgentRunView"]["properties"]["safe_output"]
    variant_names = {
        item["$ref"].rsplit("/", maxsplit=1)[-1]
        for item in safe_output["anyOf"]
        if "$ref" in item
    }

    assert {
        "IntakeFollowUpSafeOutput",
        "LocationConfirmationSafeOutput",
        "CropSelectionSafeOutput",
        "CompletedAgentSafeOutput",
        "FailedAgentSafeOutput",
    } <= variant_names
    assert schemas["CompletedAgentSafeOutput"]["properties"]["crop_ranking"] == {
        "$ref": "#/components/schemas/CropRankingResponse"
    }
    assert schemas["CompletedAgentSafeOutput"]["properties"]["finance"] == {
        "$ref": "#/components/schemas/FinancialProjectionResult"
    }
    assert schemas["CompletedAgentSafeOutput"]["properties"]["season_plan"] == {
        "$ref": "#/components/schemas/CalendarResult"
    }
