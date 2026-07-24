import pytest

from agrisense_api.agent.routing import AgentIntent, route_intent


@pytest.mark.parametrize(
    ("message", "missing_fields", "expected"),
    [
        ("Please recommend crops", ["budget"], AgentIntent.CONTINUE_INTAKE),
        ("Which crop should I grow?", [], AgentIntent.RECOMMENDATIONS),
        ("I select rice", [], AgentIntent.CROP_SELECTION),
        ("Show my season plan", [], AgentIntent.SEASON_PLAN),
        ("Can you explain that?", [], AgentIntent.FOLLOW_UP),
    ],
)
def test_intent_routing(
    message: str,
    missing_fields: list[str],
    expected: AgentIntent,
) -> None:
    assert route_intent(message, missing_fields) is expected
