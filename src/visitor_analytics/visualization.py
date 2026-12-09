"""Annotated-video rendering for transient tracks and aggregate counters."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from visitor_analytics.config import CountingConfig
from visitor_analytics.counter import TrafficSnapshot
from visitor_analytics.schemas import TrackedPerson


class VideoWriterError(RuntimeError):
    """Raised when annotated output cannot be created."""


class AnnotatedVideoWriter:
    def __init__(
        self, path: str | Path, fps: float, frame_size: tuple[int, int]
    ) -> None:
        if fps <= 0:
            raise ValueError("Output video FPS must be greater than zero")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=f"{self.path.stem}-", suffix=self.path.suffix
        )
        os.close(file_descriptor)
        self._temporary_path = Path(temporary_name)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self._writer = cv2.VideoWriter(
            str(self._temporary_path), fourcc, fps, frame_size
        )
        if not self._writer.isOpened():
            self._writer.release()
            self._temporary_path.unlink(missing_ok=True)
            raise VideoWriterError(f"OpenCV cannot create annotated video: {self.path}")
        self.frame_size = frame_size
        self._frames_written = 0
        self._closed = False

    def write(self, frame: NDArray[np.uint8]) -> None:
        height, width = frame.shape[:2]
        if (width, height) != self.frame_size:
            raise VideoWriterError(
                f"Annotated frame is {width}x{height}; expected {self.frame_size[0]}x{self.frame_size[1]}"
            )
        self._writer.write(frame)
        self._frames_written += 1

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._writer.release()
        destination_staging = self.path.with_name(f".{self.path.name}.staging")
        try:
            _validate_video(self._temporary_path, self._frames_written)
            shutil.copy2(self._temporary_path, destination_staging)
            os.replace(destination_staging, self.path)
            _validate_video(self.path, self._frames_written)
        finally:
            self._temporary_path.unlink(missing_ok=True)
            destination_staging.unlink(missing_ok=True)

    def __enter__(self) -> "AnnotatedVideoWriter":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def annotate_frame(
    frame: NDArray[np.uint8],
    tracks: list[TrackedPerson],
    snapshot: TrafficSnapshot,
    counting: CountingConfig,
    timestamp_seconds: float,
    source_size: tuple[int, int],
    *,
    privacy_blur_upper_body: bool = False,
) -> NDArray[np.uint8]:
    """Draw tracks and source-coordinate geometry on a display-sized frame."""

    annotated = frame.copy()
    height, width = annotated.shape[:2]
    source_width, source_height = source_size
    scale_x = width / source_width
    scale_y = height / source_height

    for roi in counting.rois:
        points = np.asarray(
            [[round(x * scale_x), round(y * scale_y)] for x, y in roi.points],
            dtype=np.int32,
        )
        cv2.polylines(annotated, [points], True, (0, 200, 255), 2)
        anchor = tuple(points[0])
        cv2.putText(
            annotated,
            f"ROI: {roi.id}",
            anchor,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 200, 255),
            2,
            cv2.LINE_AA,
        )

    for line in counting.lines:
        start = (round(line.start[0] * scale_x), round(line.start[1] * scale_y))
        end = (round(line.end[0] * scale_x), round(line.end[1] * scale_y))
        cv2.line(annotated, start, end, (255, 160, 0), 3)
        cv2.putText(
            annotated,
            line.id,
            start,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 160, 0),
            2,
            cv2.LINE_AA,
        )

    for track in tracks:
        x1, y1, x2, y2 = (
            round(track.bbox.x1),
            round(track.bbox.y1),
            round(track.bbox.x2),
            round(track.bbox.y2),
        )
        if privacy_blur_upper_body:
            _blur_upper_person_region(annotated, x1, y1, x2, y2)
        color = _track_color(track.track_id)
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
        label = f"ID {track.track_id}  {track.confidence:.2f}"
        cv2.putText(
            annotated,
            label,
            (x1, max(18, y1 - 7)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            color,
            2,
            cv2.LINE_AA,
        )
        if len(track.trajectory) >= 2:
            points = np.asarray(track.trajectory, dtype=np.int32)
            cv2.polylines(annotated, [points], False, color, 2)

    panel_height = 100
    overlay = annotated.copy()
    cv2.rectangle(overlay, (0, 0), (min(width, 650), panel_height), (15, 15, 15), -1)
    cv2.addWeighted(overlay, 0.72, annotated, 0.28, 0.0, annotated)
    lines = (
        f"Time {format_timestamp(timestamp_seconds)}   Visible {snapshot.visible_people}",
        f"Entry {snapshot.entry_count}   Exit {snapshot.exit_count}   Footfall {snapshot.footfall_events}",
        "Estimated occupancy "
        + ("unavailable" if snapshot.estimated_occupancy is None else str(snapshot.estimated_occupancy)),
    )
    for index, text in enumerate(lines):
        cv2.putText(
            annotated,
            text,
            (12, 27 + index * 29),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.68,
            (245, 245, 245),
            2,
            cv2.LINE_AA,
        )
    return annotated


def _validate_video(path: Path, expected_frames: int) -> None:
    """Reject incomplete containers before publishing an annotated MP4."""

    capture = cv2.VideoCapture(str(path))
    try:
        actual_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if not capture.isOpened() or actual_frames != expected_frames:
            raise VideoWriterError(
                f"Annotated video validation failed for {path}: "
                f"expected {expected_frames} frames, found {actual_frames}"
            )
    finally:
        capture.release()


def format_timestamp(seconds: float) -> str:
    milliseconds = int(round((seconds - int(seconds)) * 1000))
    whole = int(seconds)
    hours, remainder = divmod(whole, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{milliseconds:03d}"


def _track_color(track_id: int) -> tuple[int, int, int]:
    return (
        40 + (track_id * 47) % 190,
        40 + (track_id * 83) % 190,
        40 + (track_id * 131) % 190,
    )


def _blur_upper_person_region(
    frame: NDArray[np.uint8], x1: int, y1: int, x2: int, y2: int
) -> None:
    """Best-effort privacy blur; this is not a face detector or guarantee."""

    height, width = frame.shape[:2]
    left = max(0, x1)
    right = min(width, x2)
    top = max(0, y1)
    bottom = min(height, y1 + max(1, round((y2 - y1) * 0.35)))
    if right - left < 3 or bottom - top < 3:
        return
    region = frame[top:bottom, left:right]
    kernel_x = max(3, (region.shape[1] // 5) | 1)
    kernel_y = max(3, (region.shape[0] // 5) | 1)
    frame[top:bottom, left:right] = cv2.GaussianBlur(region, (kernel_x, kernel_y), 0)

