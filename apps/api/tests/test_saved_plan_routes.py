from agrisense_api.api.routes.plans import _calendar_metadata


def test_calendar_metadata_restores_timing_windows_from_completed_run() -> None:
    windows, start, end, basis = _calendar_metadata(
        {
            "season_plan": {
                "planting_window_start": "11-01",
                "planting_window_end": "11-30",
                "planning_basis": "structured_planting_window",
                "activities": [
                    {
                        "sequence": 1,
                        "timing_window": "14 days before the supported planting window",
                    },
                    {"sequence": 2, "timing_window": "11-01 to 11-30"},
                ],
            }
        }
    )

    assert windows == {
        1: "14 days before the supported planting window",
        2: "11-01 to 11-30",
    }
    assert (start, end, basis) == ("11-01", "11-30", "structured_planting_window")
