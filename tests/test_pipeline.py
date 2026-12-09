import csv
import json
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np

from visitor_analytics.config import (
    AggregationConfig,
    CountingConfig,
    CountingLineConfig,
    OutputConfig,
    RoiConfig,
    load_config,
)
from visitor_analytics.pipeline import process_video
from visitor_analytics.schemas import BoundingBox, TrackedPerson
from visitor_analytics.video_reader import VideoFrame, VideoMetadata


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class _FrameSource:
    def __init__(self) -> None:
        self.metadata = VideoMetadata("synthetic", 10.0, 100, 100, 3, 0.3)
        self.closed = False

    def frames(self):  # type: ignore[no-untyped-def]
        for index, timestamp in enumerate((0.0, 1.0, 3.0)):
            yield VideoFrame(
                image=np.zeros((50, 50, 3), dtype=np.uint8),
                frame_index=index,
                timestamp_seconds=timestamp,
                source_width=100,
                source_height=100,
            )

    def close(self) -> None:
        self.closed = True


class _Detector:
    def detect(self, frame: np.ndarray):  # type: ignore[no-untyped-def]
        return []


class _Tracker:
    def __init__(self) -> None:
        self.index = 0
        self.reset_called = False

    def reset(self) -> None:
        self.index = 0
        self.reset_called = True

    def update(self, detections, frame):  # type: ignore[no-untyped-def]
        # Coordinates are in the resized 50x50 frame; pipeline scales them to
        # 100x100 source geometry before counting.
        y2 = (20, 30, 35)[self.index]
        self.index += 1
        return [TrackedPerson(BoundingBox(20, y2 - 10, 30, y2), 1, 0.9)]


def test_pipeline_writes_consistent_video_json_and_csv(tmp_path: Path) -> None:
    base = load_config(PROJECT_ROOT / "configs/default.yaml")
    output = OutputConfig(
        annotated_video_path=tmp_path / "annotated.mp4",
        database_path=tmp_path / "unused.sqlite3",
        csv_path=tmp_path / "events.csv",
        json_path=tmp_path / "summary.json",
    )
    counting = CountingConfig(
        lines=(
            CountingLineConfig("door", (0, 50), (100, 50), "negative_to_positive"),
        ),
        rois=(RoiConfig("all", ((0, 0), (100, 0), (100, 100), (0, 100))),),
        crossing_cooldown_seconds=1.0,
        line_hysteresis_pixels=1.0,
    )
    config = replace(
        base,
        output=output,
        counting=counting,
        aggregation=AggregationConfig(interval_minutes=1),
    )
    tracker = _Tracker()

    result = process_video(
        config,
        detector=_Detector(),
        tracker=tracker,
        frame_source=_FrameSource(),
    )

    assert tracker.reset_called
    assert result.traffic.entry_count == 1
    assert result.performance.processed_frames == 3
    assert output.annotated_video_path.is_file()
    capture = cv2.VideoCapture(str(output.annotated_video_path))
    assert int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) == 3
    capture.release()

    payload = json.loads(output.json_path.read_text(encoding="utf-8"))
    assert payload["traffic"]["entry_count"] == 1
    assert payload["semantics"]["track_ids"].startswith("temporary")
    with output.csv_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1
    assert rows[0]["direction"] == "entry"

