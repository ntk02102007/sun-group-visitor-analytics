"""Local video input with source timestamps and an RTSP-ready abstraction."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import Iterator

import cv2
import numpy as np
from numpy.typing import NDArray

LOGGER = logging.getLogger(__name__)


class VideoReaderError(RuntimeError):
    """Base exception for video source failures."""


class InvalidVideoError(VideoReaderError):
    """Raised when a local video cannot be opened or has invalid metadata."""


class VideoDecodeError(VideoReaderError):
    """Raised after too many consecutive corrupted or unreadable frames."""


@dataclass(frozen=True)
class VideoMetadata:
    source: str
    fps: float
    width: int
    height: int
    frame_count: int
    duration_seconds: float


@dataclass(frozen=True)
class VideoFrame:
    image: NDArray[np.uint8]
    frame_index: int
    timestamp_seconds: float
    source_width: int
    source_height: int


class FrameSource(ABC):
    """Minimal interface shared by offline files and future RTSP sources."""

    @property
    @abstractmethod
    def metadata(self) -> VideoMetadata:
        """Return immutable source metadata."""

    @abstractmethod
    def frames(self) -> Iterator[VideoFrame]:
        """Yield decoded frames in source order."""

    @abstractmethod
    def close(self) -> None:
        """Release source resources."""


class VideoReader(FrameSource):
    """Read a local video with sampling, resizing, and media timestamps."""

    def __init__(
        self,
        path: str | Path,
        *,
        sample_every_n_frames: int = 1,
        resize_to: tuple[int, int] | None = None,
        max_consecutive_decode_errors: int = 5,
    ) -> None:
        if sample_every_n_frames <= 0:
            raise ValueError("sample_every_n_frames must be greater than zero")
        if max_consecutive_decode_errors <= 0:
            raise ValueError("max_consecutive_decode_errors must be greater than zero")
        if resize_to is not None and (resize_to[0] <= 0 or resize_to[1] <= 0):
            raise ValueError("resize_to dimensions must be greater than zero")

        self.path = Path(path).expanduser().resolve()
        if not self.path.is_file():
            raise InvalidVideoError(f"Video file does not exist: {self.path}")

        self.sample_every_n_frames = sample_every_n_frames
        self.resize_to = resize_to
        self.max_consecutive_decode_errors = max_consecutive_decode_errors
        self._capture = cv2.VideoCapture(str(self.path))
        if not self._capture.isOpened():
            self._capture.release()
            raise InvalidVideoError(f"OpenCV cannot open video: {self.path}")

        try:
            self._metadata = self._read_metadata()
        except Exception:
            self._capture.release()
            raise
        self._closed = False

    @property
    def metadata(self) -> VideoMetadata:
        return self._metadata

    def _read_metadata(self) -> VideoMetadata:
        fps = float(self._capture.get(cv2.CAP_PROP_FPS))
        width = int(round(self._capture.get(cv2.CAP_PROP_FRAME_WIDTH)))
        height = int(round(self._capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
        frame_count = int(round(self._capture.get(cv2.CAP_PROP_FRAME_COUNT)))
        if not np.isfinite(fps) or fps <= 0:
            raise InvalidVideoError(f"Video reports an invalid FPS value: {fps}")
        if width <= 0 or height <= 0:
            raise InvalidVideoError(f"Video reports invalid dimensions: {width}x{height}")
        if frame_count < 0:
            raise InvalidVideoError(f"Video reports an invalid frame count: {frame_count}")
        duration = frame_count / fps if frame_count else 0.0
        return VideoMetadata(
            source=str(self.path),
            fps=fps,
            width=width,
            height=height,
            frame_count=frame_count,
            duration_seconds=duration,
        )

    def frames(self) -> Iterator[VideoFrame]:
        if self._closed:
            raise VideoReaderError("VideoReader is closed")

        self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
        frame_index = 0
        consecutive_errors = 0
        while self._metadata.frame_count == 0 or frame_index < self._metadata.frame_count:
            ok, image = self._capture.read()
            if not ok or image is None:
                if self._metadata.frame_count == 0:
                    break
                consecutive_errors += 1
                if consecutive_errors >= self.max_consecutive_decode_errors:
                    raise VideoDecodeError(
                        "Exceeded maximum consecutive decode errors "
                        f"near frame {frame_index} in {self.path}"
                    )
                LOGGER.warning(
                    "Skipping unreadable video frame",
                    extra={"frame_index": frame_index, "source": str(self.path)},
                )
                frame_index += 1
                self._capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
                continue

            consecutive_errors = 0
            current_index = frame_index
            frame_index += 1
            if current_index % self.sample_every_n_frames != 0:
                continue

            position_ms = float(self._capture.get(cv2.CAP_PROP_POS_MSEC))
            fallback_seconds = current_index / self._metadata.fps
            timestamp_seconds = (
                position_ms / 1000.0
                if np.isfinite(position_ms) and position_ms >= 0
                else fallback_seconds
            )
            # Some backends return zero for every frame. The FPS fallback keeps
            # offline time monotonic while remaining tied to the source media.
            if current_index > 0 and timestamp_seconds <= 0:
                timestamp_seconds = fallback_seconds

            source_height, source_width = image.shape[:2]
            if self.resize_to is not None:
                image = cv2.resize(image, self.resize_to, interpolation=cv2.INTER_AREA)
            yield VideoFrame(
                image=image,
                frame_index=current_index,
                timestamp_seconds=timestamp_seconds,
                source_width=source_width,
                source_height=source_height,
            )

    def close(self) -> None:
        if not self._closed:
            self._capture.release()
            self._closed = True

    def __enter__(self) -> "VideoReader":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

