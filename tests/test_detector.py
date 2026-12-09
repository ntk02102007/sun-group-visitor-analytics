from types import SimpleNamespace

import numpy as np
import pytest

from visitor_analytics.config import DetectionConfig
from visitor_analytics.detector import DetectorError, Yolo11PersonDetector


class _Tensor:
    def __init__(self, value: object) -> None:
        self.value = np.asarray(value)

    def detach(self) -> "_Tensor":
        return self

    def cpu(self) -> "_Tensor":
        return self

    def numpy(self) -> np.ndarray:
        return self.value


class _Boxes:
    def __init__(self) -> None:
        self.xyxy = _Tensor([[1, 2, 30, 40], [5, 6, 10, 12]])
        self.conf = _Tensor([0.9, 0.8])
        self.cls = _Tensor([0, 2])

    def __len__(self) -> int:
        return 2


class _Model:
    def __init__(self) -> None:
        self.kwargs: dict[str, object] = {}

    def predict(self, **kwargs: object) -> list[object]:
        self.kwargs = kwargs
        return [SimpleNamespace(boxes=_Boxes())]


def test_yolo_adapter_requests_only_person_and_returns_xyxy() -> None:
    model = _Model()
    config = DetectionConfig(device="cpu", confidence_threshold=0.3, iou_threshold=0.6)
    detector = Yolo11PersonDetector(config, model=model)

    detections = detector.detect(np.zeros((50, 60, 3), dtype=np.uint8))

    assert model.kwargs["classes"] == [0]
    assert model.kwargs["conf"] == pytest.approx(0.3)
    assert model.kwargs["iou"] == pytest.approx(0.6)
    assert len(detections) == 1
    assert detections[0].bbox.x1 == 1
    assert detections[0].bbox.y2 == 40
    assert detections[0].confidence == pytest.approx(0.9)


def test_detector_rejects_non_bgr_input() -> None:
    detector = Yolo11PersonDetector(DetectionConfig(device="cpu"), model=_Model())

    with pytest.raises(DetectorError, match="three channels"):
        detector.detect(np.zeros((20, 20), dtype=np.uint8))

