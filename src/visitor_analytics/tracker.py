"""ByteTrack adapter with session-local IDs and bounded trajectories."""

from __future__ import annotations

from collections import defaultdict, deque
from types import SimpleNamespace
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from visitor_analytics.config import TrackingConfig
from visitor_analytics.schemas import BoundingBox, Detection, TrackedPerson


class TrackerError(RuntimeError):
    """Raised when the tracker cannot initialize or update."""


class MultiObjectTracker(Protocol):
    def update(
        self, detections: list[Detection], frame: NDArray[np.uint8]
    ) -> list[TrackedPerson]:
        """Associate current detections with session-local track IDs."""

    def reset(self) -> None:
        """Clear state before processing a different source session."""


class _DetectionBatch:
    """NumPy detection view expected by Ultralytics' BYTETracker API."""

    def __init__(
        self,
        xyxy: NDArray[np.float32],
        confidence: NDArray[np.float32],
        classes: NDArray[np.float32],
    ) -> None:
        self.xyxy = xyxy
        self.conf = confidence
        self.cls = classes

    @property
    def xywh(self) -> NDArray[np.float32]:
        result = self.xyxy.copy()
        result[:, 0] = (self.xyxy[:, 0] + self.xyxy[:, 2]) / 2.0
        result[:, 1] = (self.xyxy[:, 1] + self.xyxy[:, 3]) / 2.0
        result[:, 2] = self.xyxy[:, 2] - self.xyxy[:, 0]
        result[:, 3] = self.xyxy[:, 3] - self.xyxy[:, 1]
        return result

    def __len__(self) -> int:
        return len(self.xyxy)

    def __getitem__(self, index: object) -> "_DetectionBatch":
        return _DetectionBatch(
            np.asarray(self.xyxy[index], dtype=np.float32).reshape(-1, 4),
            np.asarray(self.conf[index], dtype=np.float32).reshape(-1),
            np.asarray(self.cls[index], dtype=np.float32).reshape(-1),
        )


class UltralyticsByteTracker:
    """Thin compatibility boundary around Ultralytics' ByteTrack engine."""

    def __init__(self, config: TrackingConfig, engine: object | None = None) -> None:
        self.config = config
        self._engine = engine if engine is not None else self._build_engine()
        self._histories: defaultdict[int, deque[tuple[float, float]]] = defaultdict(
            lambda: deque(maxlen=config.trajectory_history_length)
        )

    def _build_engine(self) -> object:
        try:
            from ultralytics.trackers.byte_tracker import BYTETracker

            arguments = SimpleNamespace(
                tracker_type="bytetrack",
                track_high_thresh=self.config.track_high_threshold,
                track_low_thresh=self.config.track_low_threshold,
                new_track_thresh=self.config.new_track_threshold,
                track_buffer=self.config.track_buffer_frames,
                match_thresh=self.config.match_threshold,
                fuse_score=self.config.fuse_score,
            )
            return BYTETracker(arguments)
        except Exception as exc:
            raise TrackerError(
                "Unable to initialize Ultralytics ByteTrack; install a compatible "
                f"'ml' extra: {exc}"
            ) from exc

    def update(
        self, detections: list[Detection], frame: NDArray[np.uint8]
    ) -> list[TrackedPerson]:
        batch = _to_detection_batch(detections)
        try:
            raw_tracks = self._engine.update(batch, frame)
        except Exception as exc:
            raise TrackerError(f"ByteTrack update failed: {exc}") from exc

        array = np.asarray(raw_tracks, dtype=float)
        if array.size == 0:
            return []
        array = array.reshape(-1, array.shape[-1])
        if array.shape[1] < 6:
            raise TrackerError(
                f"ByteTrack returned {array.shape[1]} columns; at least 6 are required"
            )

        tracked: list[TrackedPerson] = []
        active_ids: set[int] = set()
        for row in array:
            track_id = int(row[4])
            bbox = BoundingBox(*(float(value) for value in row[:4]))
            confidence = float(row[5])
            self._histories[track_id].append(bbox.footpoint)
            active_ids.add(track_id)
            tracked.append(
                TrackedPerson(
                    bbox=bbox,
                    track_id=track_id,
                    confidence=max(0.0, min(1.0, confidence)),
                    trajectory=tuple(self._histories[track_id]),
                )
            )

        # Histories are bounded per track; discard tracks the engine has fully
        # removed when that public state is available.
        removed = getattr(self._engine, "removed_stracks", ())
        for item in removed:
            removed_id = int(getattr(item, "track_id", -1))
            if removed_id not in active_ids:
                self._histories.pop(removed_id, None)
        return tracked

    def reset(self) -> None:
        reset = getattr(self._engine, "reset", None)
        if callable(reset):
            reset()
        else:
            self._engine = self._build_engine()
        self._histories.clear()


def _to_detection_batch(detections: list[Detection]) -> _DetectionBatch:
    if not detections:
        return _DetectionBatch(
            np.empty((0, 4), dtype=np.float32),
            np.empty((0,), dtype=np.float32),
            np.empty((0,), dtype=np.float32),
        )
    return _DetectionBatch(
        np.asarray(
            [
                [item.bbox.x1, item.bbox.y1, item.bbox.x2, item.bbox.y2]
                for item in detections
            ],
            dtype=np.float32,
        ),
        np.asarray([item.confidence for item in detections], dtype=np.float32),
        np.asarray([item.class_id for item in detections], dtype=np.float32),
    )

