import json
from pathlib import Path

import pandas as pd
import pytest

from dashboard.data import (
    DashboardDataError,
    aggregate_traffic,
    discover_runs,
    filter_events,
    load_demographics,
    load_events,
    peak_periods,
    synthetic_nationality_data,
)


def _write_run(tmp_path: Path) -> tuple[Path, Path]:
    outputs = tmp_path / "outputs"
    outputs.mkdir()
    summary = {
        "source_id": "camera-01",
        "source_metadata": {
            "source": "authorized.mp4",
            "fps": 25.0,
            "width": 1280,
            "height": 720,
            "frame_count": 100,
            "duration_seconds": 4.0,
        },
        "traffic": {
            "entry_count": 2,
            "exit_count": 1,
            "current_visible_people": 3,
            "peak_visible_people": 5,
            "estimated_occupancy": None,
        },
        "performance": {
            "processed_frames": 50,
            "source_duration_processed_seconds": 2.0,
        },
        "semantics": {},
    }
    summary_path = outputs / "camera_01_summary.json"
    summary_path.write_text(json.dumps(summary), encoding="utf-8")
    events_path = outputs / "camera_01_crossing_events.csv"
    events_path.write_text(
        "source_id,line_id,track_id,direction,timestamp_seconds\n"
        "camera-01,door,1,entry,10\n"
        "camera-01,door,2,exit,70\n"
        "camera-01,door,3,entry,80\n",
        encoding="utf-8",
    )
    return summary_path, events_path


def test_discovers_and_pairs_run_artifacts(tmp_path: Path) -> None:
    _write_run(tmp_path)
    runs = discover_runs(tmp_path / "outputs")

    assert len(runs) == 1
    assert runs[0].source_id == "camera-01"
    assert runs[0].events_path is not None
    assert runs[0].video_path is None
    assert runs[0].completion_ratio == pytest.approx(0.5)


def test_event_filtering_aggregation_and_peak_periods(tmp_path: Path) -> None:
    _, path = _write_run(tmp_path)
    events = load_events(path)

    selected = filter_events(events, 0, 75)
    aggregated = aggregate_traffic(events, 1, 0, 120)
    peaks = peak_periods(aggregated)

    assert len(selected) == 2
    assert aggregated["entry_count"].tolist() == [1, 1, 0]
    assert aggregated["exit_count"].tolist() == [0, 1, 0]
    assert int(aggregated["total_traffic"].sum()) == 3
    assert peaks.iloc[0]["interval_label"] == "00:01:00"
    assert int(peaks.iloc[0]["total_traffic"]) == 2


def test_empty_events_still_produce_continuous_intervals() -> None:
    events = pd.DataFrame(
        columns=("source_id", "line_id", "track_id", "direction", "timestamp_seconds")
    )

    aggregated = aggregate_traffic(events, 5, 0, 600)

    assert aggregated["interval_start_seconds"].tolist() == [0.0, 300.0, 600.0]
    assert aggregated["total_traffic"].sum() == 0


def test_invalid_crossing_direction_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "invalid.csv"
    path.write_text(
        "source_id,line_id,track_id,direction,timestamp_seconds\n"
        "camera,door,1,sideways,1.0\n",
        encoding="utf-8",
    )

    with pytest.raises(DashboardDataError, match="directions"):
        load_events(path)


def test_authorized_demographic_schema_and_synthetic_labels(tmp_path: Path) -> None:
    path = tmp_path / "demographics.csv"
    path.write_text(
        "dimension,category,count,status,source\n"
        "age_group,25–34,12,estimated,Authorized research\n"
        "nationality,Vietnam,20,measured,Ticketing aggregate\n",
        encoding="utf-8",
    )

    demographic = load_demographics(path)
    synthetic = synthetic_nationality_data()

    assert set(demographic["dimension"]) == {"age_group", "nationality"}
    assert set(demographic["status"]) == {"estimated", "measured"}
    assert set(synthetic["status"]) == {"synthetic"}
    assert synthetic["source"].str.contains("not linked to CCTV").all()


def test_negative_demographic_count_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "negative.csv"
    path.write_text(
        "dimension,category,count,status,source\n"
        "nationality,Vietnam,-1,measured,Ticketing\n",
        encoding="utf-8",
    )

    with pytest.raises(DashboardDataError, match="negative"):
        load_demographics(path)

