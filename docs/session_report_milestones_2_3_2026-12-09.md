# Detection, Tracking, and Counting Session Report — 2026-12-09

## Completed source

- YOLO11n COCO-person detector adapter with typed XYXY/confidence output and CPU/CUDA/MPS selection.
- Ultralytics ByteTrack adapter with temporary session IDs, configurable thresholds, reset behavior, and bounded footpoint histories.
- Finite-line and polygon-ROI geometry with hysteresis, cooldown, duplicate suppression, bidirectional crossing, and re-entry.
- Entry, exit, footfall events, visible and estimated occupancy, flow rate, configurable peak interval, peak hour, and observed track dwell summaries.
- Annotated MP4, crossing CSV, summary/performance JSON, and process CLI.
- Dedicated provisional configuration for an authorized 1280×720 copy of the requested airport video.

## Verification performed

```text
Static compilation: passed

Base synthetic suite:
36 passed in 0.19 seconds

Pinned ML compatibility smoke:
Python 3.11.18 Linux/arm64
PyTorch 2.5.1
torchvision 0.20.1
Ultralytics 8.3.40
lapx 0.13.1
OpenCV 4.10.0
NumPy 2.0.2

Actual ByteTrack: one track in each of two frames; ID retained across frames
Actual YOLO11n: official weight loaded; CPU inference completed on a synthetic blank image
Post-ML full suite: 36 passed in 0.15 seconds

Final coverage run before the fail-fast CLI regression addition:
36 passed in 0.33 seconds; total coverage 83.74%; configured 80% gate passed

Exact final-source regression:
37 passed in 0.16 seconds
```

The pipeline integration test wrote a three-frame MP4, JSON summary, and CSV event file in a temporary directory and checked agreement between artifacts. These fixtures were removed with the disposable test environment.

## Dependency findings

- Unbounded future PyTorch 2.15 on Linux/arm64 attempted to pull CUDA 13 packages, so the evaluated PyTorch/torchvision pair is pinned.
- Unbounded Ultralytics 8.4 selected OpenCV 5 while the project used OpenCV headless 4, so the YOLO11-era evaluated pair is pinned to Ultralytics 8.3.40 and OpenCV 4.10.
- ByteTrack's `lapx` requirement was not part of Ultralytics' base dependency metadata and attempted runtime auto-installation. It is now explicit and pinned.
- Minimal Debian/Ubuntu images need `libgl1` and `libglib2.0-0` for full OpenCV.

## Blockers

- The requested YouTube source did not expose a reusable license in metadata, so it was not downloaded or processed.
- No real-video accuracy or throughput result is reported.
- The provisional airport line and ROI have not been visually calibrated.
- The host still lacks a persistent Python 3.11 environment, so native Apple MPS performance was not measured.
- SQLite aggregation and dashboard work remain later milestones.

