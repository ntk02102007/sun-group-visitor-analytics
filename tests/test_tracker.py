import numpy as np

from visitor_analytics.config import TrackingConfig
from visitor_analytics.schemas import BoundingBox, Detection
from visitor_analytics.tracker import UltralyticsByteTracker


class _FakeEngine:
    def __init__(self) -> None:
        self.calls = 0
        self.reset_calls = 0
        self.removed_stracks: list[object] = []
        self.last_batch: object | None = None

    def update(self, batch: object, frame: np.ndarray) -> np.ndarray:
        self.last_batch = batch
        self.calls += 1
        x_shift = self.calls - 1
        return np.asarray([[10 + x_shift, 5, 30 + x_shift, 45, 7, 0.85, 0, 0]])

    def reset(self) -> None:
        self.reset_calls += 1


def test_tracker_converts_detections_and_maintains_bounded_history() -> None:
    engine = _FakeEngine()
    tracker = UltralyticsByteTracker(
        TrackingConfig(trajectory_history_length=2), engine=engine
    )
    detection = Detection(BoundingBox(10, 5, 30, 45), 0.85)
    frame = np.zeros((50, 50, 3), dtype=np.uint8)

    first = tracker.update([detection], frame)[0]
    tracker.update([detection], frame)
    third = tracker.update([detection], frame)[0]

    assert first.track_id == 7
    assert first.confidence == 0.85
    assert len(third.trajectory) == 2
    assert third.trajectory[-1] == (22.0, 45.0)
    assert len(engine.last_batch) == 1  # type: ignore[arg-type]
    assert engine.last_batch.xywh.tolist() == [[20.0, 25.0, 20.0, 40.0]]  # type: ignore[union-attr]


def test_tracker_reset_clears_state() -> None:
    engine = _FakeEngine()
    tracker = UltralyticsByteTracker(TrackingConfig(), engine=engine)
    tracker.reset()
    assert engine.reset_calls == 1

