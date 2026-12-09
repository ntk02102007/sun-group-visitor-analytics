"""Replaceable person-detector contract and YOLO11 COCO adapter."""

from __future__ import annotations

from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from visitor_analytics.config import DetectionConfig
from visitor_analytics.schemas import BoundingBox, Detection


class DetectorError(RuntimeError):
    """Raised when a detector cannot initialize or infer."""


class PersonDetector(Protocol):
    def detect(self, frame: NDArray[np.uint8]) -> list[Detection]:
        """Return person-class detections in frame coordinates."""


class Yolo11PersonDetector:
    """Ultralytics YOLO11 detector restricted to COCO class 0 (person)."""

    PERSON_CLASS_ID = 0

    def __init__(self, config: DetectionConfig, model: object | None = None) -> None:
        self.config = config
        self.device = _resolve_device(config.device)
        if model is not None:
            self._model = model
            return
        try:
            from ultralytics import YOLO

            self._model = YOLO(config.model)
        except Exception as exc:
            raise DetectorError(
                f"Unable to load YOLO model {config.model!r}: {exc}"
            ) from exc

    def detect(self, frame: NDArray[np.uint8]) -> list[Detection]:
        if frame.ndim != 3 or frame.shape[2] != 3:
            raise DetectorError("YOLO input must be a BGR image with three channels")
        try:
            results = self._model.predict(
                source=frame,
                classes=[self.PERSON_CLASS_ID],
                conf=self.config.confidence_threshold,
                iou=self.config.iou_threshold,
                imgsz=self.config.image_size,
                device=self.device,
                verbose=False,
            )
        except Exception as exc:
            raise DetectorError(f"YOLO person inference failed: {exc}") from exc

        if not results:
            return []
        boxes = getattr(results[0], "boxes", None)
        if boxes is None or len(boxes) == 0:
            return []

        xyxy = boxes.xyxy.detach().cpu().numpy()
        confidences = boxes.conf.detach().cpu().numpy()
        classes = boxes.cls.detach().cpu().numpy().astype(int)
        detections: list[Detection] = []
        for coordinates, confidence, class_id in zip(xyxy, confidences, classes):
            if int(class_id) != self.PERSON_CLASS_ID:
                continue
            detections.append(
                Detection(
                    bbox=BoundingBox(*(float(value) for value in coordinates[:4])),
                    confidence=float(confidence),
                    class_id=self.PERSON_CLASS_ID,
                )
            )
        return detections


def _resolve_device(requested: str) -> str | int:
    normalized = requested.strip().lower()
    if normalized != "auto":
        return requested
    try:
        import torch
    except ImportError as exc:
        raise DetectorError(
            "PyTorch is required for YOLO inference; install the 'ml' extra"
        ) from exc

    if torch.cuda.is_available():
        return 0
    mps = getattr(torch.backends, "mps", None)
    if mps is not None and mps.is_available():
        return "mps"
    return "cpu"

