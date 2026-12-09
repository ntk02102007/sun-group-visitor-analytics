import json
from pathlib import Path

from streamlit.testing.v1 import AppTest


def _dashboard_fixture(tmp_path: Path) -> None:
    outputs = tmp_path / "outputs"
    outputs.mkdir()
    summary = {
        "source_id": "presentation-camera",
        "source_metadata": {
            "source": "authorized.mp4",
            "fps": 25.0,
            "width": 1280,
            "height": 720,
            "frame_count": 100,
            "duration_seconds": 4.0,
        },
        "traffic": {
            "entry_count": 1,
            "exit_count": 1,
            "current_visible_people": 4,
            "peak_visible_people": 7,
            "estimated_occupancy": None,
            "peak_interval": {
                "start_seconds": 0,
                "end_seconds": 60,
                "crossing_events": 2,
            },
        },
        "performance": {
            "processed_frames": 50,
            "source_duration_processed_seconds": 2.0,
        },
        "semantics": {"track_ids": "temporary"},
    }
    (outputs / "presentation_summary.json").write_text(
        json.dumps(summary), encoding="utf-8"
    )
    (outputs / "presentation_crossing_events.csv").write_text(
        "source_id,line_id,track_id,direction,timestamp_seconds\n"
        "presentation-camera,door,1,entry,0.5\n"
        "presentation-camera,door,2,exit,1.5\n",
        encoding="utf-8",
    )


def test_dashboard_renders_without_exception(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _dashboard_fixture(tmp_path)
    monkeypatch.setenv("VISITOR_ANALYTICS_ROOT", str(tmp_path))
    app_path = Path(__file__).resolve().parents[1] / "dashboard/app.py"

    dashboard = AppTest.from_file(str(app_path), default_timeout=30).run()

    assert not dashboard.exception
    assert [metric.label for metric in dashboard.metric] == [
        "Entries",
        "Exits",
        "Current visible",
        "Peak visible",
        "Estimated occupancy",
    ]
    assert [metric.value for metric in dashboard.metric] == ["1", "1", "4", "7", "Unavailable"]
    assert [tab.label for tab in dashboard.tabs] == [
        "Overview",
        "Demographics",
        "Video & export",
        "Run details",
    ]
    assert len(dashboard.get("plotly_chart")) == 3
    assert len(dashboard.get("download_button")) == 3
    assert any("Partial processing run" in warning.value for warning in dashboard.warning)

