# Visitor Analytics Implementation Plan

Last updated: 2026-12-09

Status values: `COMPLETE`, `IN PROGRESS`, `PLANNED`, `BLOCKED`.

## Current environment and scope

- Repository at session start: empty directory, not initialized as Git.
- Host: Apple Silicon M4 Pro (16-core integrated GPU), macOS arm64, Metal supported.
- Available Python at session start: Apple system Python 3.9.6 only. The project target is Python 3.11.
- Project dependencies at session start: not installed.
- Input video: an authorized-by-user 1280×720 MP4 is present at `data/raw/airport_sfo_authorized.mp4`; checksum and metadata are recorded in `docs/video_source_authorization.md`.
- Current scope: Milestones 1–3 prototype implementation plus an artifact-backed Milestone 5 dashboard. SQLite interval persistence remains future work.

## Milestone 1 — Project Foundation (`COMPLETE` for implementation; external checks noted below)

### Deliverables

- Repository layout, Git ignore rules, packaging metadata, logging, and validated YAML settings.
- Replaceable local video source interface with metadata, source timestamps, sampling, resizing, and explicit error handling.
- Synthetic tests for configuration, metadata, timestamps, sampling, resizing, and invalid inputs.
- Architecture, privacy, environment, and troubleshooting documentation.

### Dependencies

- Python 3.11.
- Runtime: NumPy, PyYAML, and OpenCV headless.
- Development: pytest and pytest-cov.
- An authorized real MP4 is not required for unit tests.

### Acceptance criteria

- `python -m visitor_analytics.cli validate-config --config configs/default.yaml` succeeds.
- Synthetic video tests validate metadata and source timestamps.
- Invalid and missing inputs produce actionable domain exceptions.
- `pytest` passes under Python 3.11.
- Real-video integration is reported as blocked until an authorized input is supplied.

### Validation commands

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m visitor_analytics.cli validate-config --config configs/default.yaml
pytest
```

### Session results

- Implementation: complete for the scoped foundation. Configuration, structured logging, CLI validation, replaceable frame-source interface, local OpenCV reader, source timestamps, sampling, resizing, metadata, and domain error handling are implemented.
- Target-runtime verification: package built and installed successfully in an isolated official Python 3.11.18 Linux/arm64 container.
- Configuration validation: passed with `configs/default.yaml`.
- Automated tests: **18 passed in 0.14 seconds** on the initial full run, **18 passed in 0.24 seconds** on the coverage run, and **18 passed in 0.13 seconds** on the exact final-source regression, using pytest 8.4.2, OpenCV headless 4.14.0.94, NumPy 2.4.6, and PyYAML 6.0.4.
- Coverage gate: passed at **84.05%**, above the configured 80% minimum.
- Static compilation: passed for `src/` and `tests/` after directing the system Python bytecode cache to `/tmp` (the sandbox blocks its default user cache directory).
- Generated-output inspection: no analytics output was expected or produced in Milestone 1.
- Authorized MP4 end-to-end check: `BLOCKED` — input video is absent.
- Git initialization: `BLOCKED` — the managed workspace permits reading but not creating/writing `.git`. The repository layout and `.gitignore` are ready; initialize Git outside this restriction.

## Milestone 2 — Detection and Tracking (`COMPLETE` for source/synthetic verification; real-video run `BLOCKED`)

### Deliverables

- Replaceable detector protocol and pretrained YOLO11n person-only adapter.
- Replaceable tracker protocol and ByteTrack baseline with session-local IDs and bounded trajectory histories.
- Annotated video writer with boxes, confidence, temporary IDs, timestamp, and configured geometry.
- Measured CPU and available accelerator baseline (FPS and frame latency percentiles).

### Dependencies and risks

- Ultralytics and PyTorch versions must be validated on Python 3.11/arm64 before locking.
- Ultralytics licensing (AGPL-3.0 and enterprise options) requires legal review for commercial deployment.
- Model weights require an authorized download and their provenance/license must be recorded.
- Apple MPS operator support may require selective CPU fallback; CUDA is unavailable on this host.

### Acceptance criteria

- Mock detector/tracker contract tests pass without weights.
- An authorized fixture produces stable temporary IDs and a playable annotated MP4.
- Actual hardware, package versions, throughput, latency, and limitations are recorded.

### Implementation results (2026-12-09)

- Added a replaceable person detector and YOLO11n COCO class-0 adapter returning typed XYXY/confidence detections.
- Added device selection for CPU, CUDA, and Apple MPS when available.
- Added a replaceable Ultralytics ByteTrack adapter with explicit thresholds, lapx dependency, session reset, and bounded trajectories.
- Added annotated MP4 output with boxes, confidence, temporary IDs, trajectories, configured geometry, counters, and source timestamp.
- Resolved dependency compatibility to Python 3.11, PyTorch 2.5.1, torchvision 0.20.1, Ultralytics 8.3.40, lapx 0.13.1, OpenCV 4.10.0, and NumPy 2.0.2. Unbounded future versions were rejected after they attempted CUDA-heavy and conflicting OpenCV resolution.
- Actual API smoke result: ByteTrack returned one track on each of two frames and retained the same ID; YOLO11n official weight loaded and completed CPU inference on a synthetic image.
- Full real-video throughput/latency and annotated footage: `READY, NOT YET RUN`; the authorized local video is now present.
- Apple MPS measurement: `BLOCKED` pending a persistent host Python 3.11/ML environment.

### Validation commands

```bash
pytest tests/test_detector.py tests/test_tracker.py tests/test_visualization.py
visitor-analytics process --config configs/default.yaml
```

## Milestone 3 — People Counting (`COMPLETE` for source/synthetic verification; camera calibration `BLOCKED`)

### Deliverables

- Configurable directed lines and polygon ROIs.
- Debounced bidirectional crossing events with hysteresis/cooldown and legitimate re-entry support.
- Visible count, estimated occupancy, flow intervals, peak intervals, and continuously observed dwell estimates.
- CSV/JSON crossing-event export and synthetic trajectory tests.

### Dependencies

- Milestone 2 track observations and source timestamps.
- Camera-specific line direction and initial occupancy configuration.

### Acceptance criteria

- Synthetic tests cover jitter, standing near a line, missed observations, duplicate suppression, re-entry, ROI inclusion, and boundary behavior.
- Crossing events are distinct from unique-visitor claims.

### Implementation results (2026-12-09)

- Added source-coordinate, bottom-center footpoint counting over finite line segments and polygon ROIs.
- Added line hysteresis and per-track/line cooldown for jitter and duplicate suppression, while allowing later exit/re-entry by the same temporary track.
- Added entry, exit, entry-event footfall, current/peak visible ROI count, optional estimated occupancy, flow rate per source minute, configurable peak interval, fixed peak hour, and first-to-last observed track dwell summaries.
- Added crossing-event CSV and traffic/performance JSON prototype exports. SQLite interval persistence remains Milestone 4.
- Synthetic tests cover bidirectional crossings, duplicate suppression, legitimate re-entry, finite-line exclusion, ROI boundaries, source-coordinate scaling, dwell, flow, peak interval/hour, and output consistency.
- Meaningful airport-video line/ROI calibration: `READY, NOT YET RUN`; the local video is now present but geometry remains provisional.
- Final exact-source automated result: **37 passed in 0.16 seconds**. The preceding coverage run passed at **83.74%**, above the configured 80% threshold.

### Validation commands

```bash
pytest tests/test_geometry.py tests/test_counter.py
```

## Milestone 4 — Data Pipeline (`PLANNED`)

### Deliverables

- Time-window aggregation for 1, 5, 15, and 60 minutes.
- SQLite repository behind a storage protocol suitable for later PostgreSQL adaptation.
- Transactional insertion/retrieval and deterministic CSV/JSON exports.
- Processing-run provenance, source metadata, and schema migration strategy.

### Dependencies

- Milestone 3 event and observation schemas.

### Acceptance criteria

- Database, CSV, and JSON aggregates agree for fixed synthetic fixtures.
- Empty and partial intervals have documented behavior.

### Validation commands

```bash
pytest tests/test_aggregator.py tests/test_storage.py tests/test_exports.py
```

## Milestone 5 — Dashboard (`COMPLETE` for the local artifact-backed MVP)

### Deliverables

- Streamlit/Plotly dashboard with source, interval, and time filters.
- Measured entry/exit/visible metrics, traffic trends, peaks, exports, and annotated playback.
- Explicit visual labels for measured, estimated, unavailable, and synthetic values.

### Dependencies

- Prototype summary/event schemas from Milestone 3 and an annotated output from Milestone 2.
- SQLite becomes the primary source after Milestone 4; the current adapter reads deterministic JSON/CSV artifacts so dashboard work does not block on storage.

### Acceptance criteria

- Dashboard totals match SQLite and exported aggregates for the same filter.
- Missing video/demographic data degrades clearly without crashing.

### Implementation results (2026-12-09)

- Added a professional dark navy, gold, and teal Streamlit interface with separate camera/source and processing-run selection.
- Added 1, 5, 15, and 60 minute aggregation, source-time filtering, measured entry/exit/current-visible/peak-visible cards, unavailable estimated-occupancy handling, Plotly traffic and trend charts, an occupancy gauge, and peak-period tables.
- Added authorized aggregate demographic CSV ingestion. Age remains unavailable without authorized data; nationality is never inferred from images. The optional synthetic nationality demonstration is explicitly labeled and unlinked from video tracks.
- Added filtered crossing-event and aggregate CSV downloads plus annotated playback. FMP4 output is converted to a cached H.264/YUV420p fast-start copy for browser compatibility.
- Added prominent warnings for partial runs and provisional camera geometry; the current airport result covers 300 of 9,458 frames (3.2%), so its metrics are demonstration values rather than a complete-video report.
- Streamlit AppTest loaded the real artifacts with zero exceptions and found five metric cards, four tabs, three Plotly charts, three download buttons, two tables, and one playable video element.
- Local server health endpoint returned `ok` and the application root returned HTTP 200.
- Final automated result after dashboard implementation: **46 passed**. Combined branch coverage for `visitor_analytics` and `dashboard` was **82.95%**, above the configured 80% threshold.

### Validation commands

```bash
pytest tests/test_dashboard_data.py tests/test_dashboard_app.py tests/test_dashboard_video.py
streamlit run dashboard/app.py
```

## Milestone 6 — Optional Demographic Analytics (`PLANNED`)

### Deliverables

- Feasibility and license review for age-group estimation on authorized evaluation data.
- Optional track-level observation aggregation with uncertainty, coverage, Unknown category, and no retained face data.
- External aggregate demographic adapter for authorized ticketing/booking/survey data.
- Clearly labeled, unlinked synthetic dashboard demographics.

### Dependencies and decision gate

- Requires privacy/legal approval, representative ground truth, model license review, and a documented benefit/risk decision.
- No image-based nationality, race, or ethnicity inference will be implemented.

### Acceptance criteria

- Feature remains disabled by default.
- No exact-age or accuracy claim is made without suitable labels.
- Synthetic external data cannot be joined to video tracks.

## Milestone 7 — Evaluation and Documentation (`PLANNED`)

### Deliverables

- Reproducible evaluation adapters for detection, MOT, crossing counts, demographics (if authorized), and performance.
- Manual crossing annotation guide and failure-case review template.
- Completed architecture, privacy, operations, deployment, and authorized RTSP migration documents.

### Dependencies

- Authorized test video and appropriate ground truth. Detection/tracking metrics require frame/object annotations; counting metrics require crossing-event annotations.

### Acceptance criteria

- Full automated suite passes.
- End-to-end run produces inspected video, database, CSV, and JSON artifacts.
- Only actually measured metrics are reported, with dataset, configuration, package versions, and hardware.
- Another developer can reproduce the verified workflow from the README.

## Known technical risks

1. **Environment mismatch:** system Python 3.9 cannot satisfy the Python 3.11 target; use a project-local 3.11 environment and never modify the system interpreter.
2. **No authorized video:** real codec, visual quality, and end-to-end integration remain unverified until `data/raw/input_video.mp4` is supplied legally.
3. **Codec portability:** OpenCV decoding/writing depends on its bundled or system codecs. Validate MP4 input and `mp4v`/H.264 output on deployment hosts.
4. **Model licensing:** Ultralytics licensing may constrain commercial distribution. Complete legal review before production use.
5. **Tracker semantics:** temporary IDs can switch or fragment and must not be presented as globally unique visitors.
6. **Camera geometry:** line directions, perspective, occlusion, entrances, and ROI definitions require per-camera calibration.
7. **Apple acceleration:** MPS may improve inference but must be measured; unsupported operations and CPU fallback can reduce gains.
8. **Demographic bias/privacy:** age estimates are uncertain and potentially biased. The optional module requires authorization, representative evaluation, aggregate reporting, and data minimization.

