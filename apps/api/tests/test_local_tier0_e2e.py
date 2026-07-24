from __future__ import annotations

from typing import Any

from httpx import ASGITransport, AsyncClient

from tests.support.local_demo_app import build_demo_app


def event_names(payload: str) -> list[str]:
    return [
        line.removeprefix("event: ")
        for line in payload.splitlines()
        if line.startswith("event: ")
    ]


async def run_message(
    client: AsyncClient,
    conversation_id: str,
    message: str,
    intake: dict[str, Any],
) -> tuple[str, dict[str, Any], list[str]]:
    accepted = await client.post(
        "/api/v1/agent/runs",
        json={
            "conversation_id": conversation_id,
            "message": message,
            "intake": intake,
            "planting_date": "2026-11-15",
        },
    )
    assert accepted.status_code == 202
    run_id = accepted.json()["run_id"]
    stream = await client.get(accepted.json()["stream_url"])
    assert stream.status_code == 200
    run = await client.get(f"/api/v1/agent/runs/{run_id}")
    return run_id, run.json(), event_names(stream.text)


async def test_complete_local_api_flow_from_incomplete_intake_to_trace() -> None:
    app = build_demo_app()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        created = await client.post("/api/v1/conversations", json={"language": "en"})
        assert created.status_code == 201
        conversation_id = created.json()["conversation_id"]
        assert created.json()["thread_id"] == conversation_id

        intake: dict[str, Any] = {
            "location": "Rangpur",
            "farm_size": {"value": 1, "unit": "acre"},
            "target_season": "Rabi",
        }
        all_events: list[str] = []
        for answer, field, value in (
            ("Loam soil", "soil_type", "loam"),
            ("Reliable irrigation", "water_availability", "reliable"),
            ("75000 BDT", "budget", 75000),
        ):
            _, waiting, events = await run_message(
                client,
                conversation_id,
                "I want a suitable winter crop." if field == "soil_type" else answer,
                intake,
            )
            all_events.extend(events)
            assert waiting["status"] == "waiting_for_input"
            assert waiting["safe_output"]["requested_field"] == field
            intake[field] = value

        run_id, location_wait, events = await run_message(
            client,
            conversation_id,
            "My required farm facts are complete.",
            intake,
        )
        all_events.extend(events)
        assert location_wait["safe_output"]["type"] == "location_confirmation"
        candidate = location_wait["safe_output"]["candidates"][0]
        confirmed = await client.post(
            f"/api/v1/conversations/{conversation_id}/confirm-location",
            json={
                "location": {
                    "display_name": candidate["display_name"],
                    "latitude": candidate["latitude"],
                    "longitude": candidate["longitude"],
                    "provider": "Nominatim / OpenStreetMap",
                }
            },
        )
        location_stream = await client.get(confirmed.json()["stream_url"])
        all_events.extend(event_names(location_stream.text))
        crop_wait = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        assert crop_wait["safe_output"]["type"] == "crop_selection"
        assert len(crop_wait["safe_output"]["crops"]) == 3
        assert crop_wait["safe_output"]["citations"]

        crop_id = crop_wait["safe_output"]["crops"][0]["crop_id"]
        selected = await client.post(
            f"/api/v1/conversations/{conversation_id}/select-crop",
            json={"crop_id": crop_id},
        )
        final_stream = await client.get(selected.json()["stream_url"])
        all_events.extend(event_names(final_stream.text))
        final = (await client.get(f"/api/v1/agent/runs/{run_id}")).json()
        trace = (await client.get(f"/api/v1/agent/runs/{run_id}/trace")).json()

    assert final["status"] == "completed"
    assert final["conversation_id"] == conversation_id
    assert len(final["safe_output"]["crop_ranking"]["ranked_crops"]) == 3
    assert final["safe_output"]["season_plan"]["activities"]
    assert float(final["safe_output"]["finance"]["total_cost_bdt"]) > 0
    assert final["safe_output"]["citations"]
    assert trace["steps"]
    ordered = [
        "location_confirmed",
        "weather_fetched",
        "rag_retrieved",
        "crops_ranked",
        "crop_selection_required",
        "season_plan_created",
        "finance_calculated",
        "final_response_created",
        "completed",
    ]
    assert [name for name in all_events if name in ordered] == ordered
