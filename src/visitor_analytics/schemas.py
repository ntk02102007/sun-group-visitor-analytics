"""Shared detection and tracking records with no model-runtime dependency."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BoundingBox:
    x1: float
    y1: float
    x2: float
    y2: float

    def __post_init__(self) -> None:
        if self.x2 < self.x1 or self.y2 < self.y1:
            raise ValueError("Bounding box maximum coordinates must not be below minima")

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    @property
    def footpoint(self) -> tuple[float, float]:
        """Bottom-center point used for ROI and line-crossing geometry."""

        return ((self.x1 + self.x2) / 2.0, self.y2)

    def scaled(self, scale_x: float, scale_y: float) -> "BoundingBox":
        return BoundingBox(
            self.x1 * scale_x,
            self.y1 * scale_y,
            self.x2 * scale_x,
            self.y2 * scale_y,
        )


@dataclass(frozen=True)
class Detection:
    bbox: BoundingBox
    confidence: float
    class_id: int = 0

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("Detection confidence must be between zero and one")


@dataclass(frozen=True)
class TrackedPerson:
    bbox: BoundingBox
    track_id: int
    confidence: float
    trajectory: tuple[tuple[float, float], ...] = ()

    def __post_init__(self) -> None:
        if self.track_id <= 0:
            raise ValueError("Track IDs must be positive and session-local")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("Tracking confidence must be between zero and one")

    def scaled(self, scale_x: float, scale_y: float) -> "TrackedPerson":
        return TrackedPerson(
            bbox=self.bbox.scaled(scale_x, scale_y),
            track_id=self.track_id,
            confidence=self.confidence,
            trajectory=tuple(
                (point[0] * scale_x, point[1] * scale_y)
                for point in self.trajectory
            ),
        )

