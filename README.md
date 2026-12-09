# Sun Group Visitor Analytics

A privacy-conscious, locally runnable prototype for aggregate visitor analytics. The implemented pipeline reads an authorized local video, detects COCO `person` objects with pretrained YOLO11n, assigns session-local ByteTrack IDs, counts directed finite-line crossings, measures ROI visibility and observed dwell time, and writes an annotated MP4 plus JSON/CSV results.

SQLite persistence remains a later milestone. A local Streamlit dashboard now presents the prototype JSON/CSV/video artifacts. Tracker IDs are temporary observations—not persistent or globally unique visitor identities.

## Implemented features

- OpenCV metadata, source timestamps, sampling, resizing, decode-error thresholds, and an interface suitable for a future authorized live source.
- Replaceable person detector returning `(x1, y1, x2, y2, confidence)`; the baseline requests only COCO class 0.
- Ultralytics ByteTrack adapter with session-local IDs and bounded trajectories.
- Configurable finite counting lines and polygon ROIs using bounding-box bottom-center footpoints.
- Hysteresis, cooldown, and finite-segment intersection to suppress jitter and duplicate events while allowing re-entry.
- Entry/inflow, exit/outflow, entry-event footfall, visible ROI occupancy, optional estimated occupancy, flow rate, configurable peak interval, peak hour, and observed track dwell time.
- Annotated MP4, crossing-event CSV, summary/performance JSON, and a best-effort optional upper-person privacy blur.
- Streamlit/Plotly dashboard with artifact discovery, source/time/interval filters, traffic charts, peak periods, CSV downloads, and browser-compatible annotated playback.

## Requirements and installation

- Python 3.11; Python 3.12 is accepted but has not been evaluated here.
- macOS, Linux, or Windows; CPU is supported, with optional CUDA or Apple MPS selection through `device: auto`.
- No paid or cloud service.
- Only authorized local footage.

Do not modify Apple/system Python. Create an isolated environment:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev,ml]'
```

The tested ML compatibility set is pinned in `pyproject.toml`: PyTorch 2.5.1, torchvision 0.20.1, Ultralytics 8.3.40, lapx 0.13.1, OpenCV 4.10, and NumPy below 2.1. Ultralytics code and model licensing requires review before proprietary/commercial deployment.

Minimal Debian/Ubuntu containers also need OpenCV's graphics runtime:

```bash
apt-get update && apt-get install -y libgl1 libglib2.0-0
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`.

## Configuration

Paths, model thresholds, tracker thresholds, line direction, ROI geometry, and outputs live in YAML. Relative paths resolve from the project root.

```yaml
detection:
  model: yolo11n.pt
  confidence_threshold: 0.25
  iou_threshold: 0.70
  image_size: 640
  device: auto

tracking:
  track_buffer_frames: 30
  trajectory_history_length: 30

counting:
  lines:
    - id: main-entrance
      start: [320, 360]
      end: [960, 360]
      entry_direction: negative_to_positive
  rois:
    - id: monitored-area
      points: [[0, 0], [1279, 0], [1279, 719], [0, 719]]
```

Geometry uses source-video pixel coordinates. It must be calibrated to a meaningful doorway or corridor; an arbitrary line can demonstrate the software but cannot establish valid entry/exit metrics.

Validate settings without loading a model or video:

```bash
python -m visitor_analytics.cli validate-config --config configs/default.yaml
```

## Process a local authorized video

Place an authorized MP4 at the configured path. Videos and generated outputs are ignored by Git.

```bash
python -m visitor_analytics.cli inspect-video --config configs/default.yaml
python -m visitor_analytics.cli process --config configs/default.yaml --max-frames 300
python -m visitor_analytics.cli process --config configs/default.yaml
```

Use `--max-frames` for a short smoke run, then omit it for the full source. The first YOLO run downloads `yolo11n.pt` from the official Ultralytics asset release unless `detection.model` points to a local approved weight file.

The provided airport configuration targets an authorized 1280×720 local copy:

```bash
python -m visitor_analytics.cli process --config configs/youtube_airport.yaml --max-frames 300
```

The linked YouTube video did not declare a reusable license. After the user explicitly confirmed permission, a 1280×720 video-only MP4 was placed at the configured path and its checksum/metadata were recorded in `docs/video_source_authorization.md`.

## Outputs and semantics

The default pipeline creates:

- `outputs/annotated_video.mp4`: boxes, confidence, temporary IDs, trajectories, source timestamp, ROI/line geometry, and live counters.
- `outputs/traffic_statistics.csv`: one row per directed crossing event.
- `outputs/traffic_statistics.json`: source metadata, traffic summary, performance measurements, and semantic labels.

`database_path` is reserved for Milestone 4 and is not written yet.

Metric definitions:

- **Visible occupancy:** current temporary tracks whose footpoints lie in the primary ROI.
- **Estimated occupancy:** `initial occupancy + entries - exits`; unavailable when initial occupancy is null.
- **Footfall events:** entry crossing events, not unique people.
- **Flow rate:** total crossing events per processed source minute.
- **Dwell time:** first-to-last observation duration of a temporary track; it may include brief ByteTrack-managed occlusions.
- **Peak interval:** busiest configured aggregation interval; **peak hour** uses fixed 60-minute buckets.

Do not report accuracy from these outputs without manually annotated ground truth.

## Interactive dashboard

Install the dashboard dependencies and start the local application:

```bash
source .venv/bin/activate
uv pip install -e '.[analytics]'
streamlit run dashboard/app.py
```

Open `http://127.0.0.1:8501`. The dashboard discovers `*_summary.json`, matching `*_crossing_events.csv`, and matching `*_annotated.mp4` files under `outputs/`. It does not run YOLO inside Streamlit.

The interface provides separate camera/source and processing-run selectors; 1, 5, 15, and 60 minute aggregation; source-time filters; measured KPI cards; entry/exit traffic charts; peak-period tables; CSV downloads; and annotated video playback. Non-browser codecs are converted to a cached H.264 copy in `outputs/.dashboard_cache/` without modifying the pipeline output.

Age and nationality panels show **Unavailable** unless an authorized aggregate demographic CSV is uploaded. The required columns are:

```text
dimension,category,count,status,source
```

`dimension` must be `age_group` or `nationality`; `status` must be `measured`, `estimated`, or `synthetic`. Nationality is never inferred from video. A clearly labeled synthetic nationality demonstration is available only after an explicit opt-in and is not associated with people or tracks in the footage.

## Tests

```bash
pytest
pytest --cov=visitor_analytics --cov=dashboard --cov-report=term-missing
```

The tests use synthetic frames, trajectories, detector results, tracker results, and temporary videos. They require no copyrighted footage or model download. A separate compatibility smoke test verified actual YOLO11n CPU inference and actual ByteTrack association.

## Error and interruption behavior

- Missing/unopenable videos and invalid metadata fail with domain-specific messages.
- Individual corrupted frames are skipped; processing stops after the configured number of consecutive decode failures rather than silently producing misleading metrics.
- Output resources are released on errors.
- Network-stream reconnect is intentionally not implemented: real CCTV/RTSP connectivity requires explicit authorization. The `FrameSource` boundary allows it later without changing detection/counting code.

## Troubleshooting

- **`python3.11: command not found`:** install Python 3.11 from an approved source and recreate `.venv`.
- **`libGL.so.1` missing on Linux:** install `libgl1` and `libglib2.0-0`.
- **OpenCV cannot open MP4:** confirm the path, permissions, local playback, and codec support. Transcode only when authorized.
- **No/fragmented tracks:** inspect detection confidence first, then tune `track_high_threshold`, `track_low_threshold`, and `track_buffer_frames` conservatively.
- **Incorrect entry/exit:** calibrate line endpoints and `entry_direction` for the actual camera. Confirm source resolution before editing geometry.
- **Negative estimated occupancy:** the initial occupancy, line direction, coverage, or event counts are inconsistent; do not hide the condition by clipping it.
- **Slow CPU inference:** test a short run, consider frame sampling or a lower image size, then measure MPS/CUDA on the target host.

## Privacy, licensing, and roadmap

No facial recognition, cross-camera identity, nationality inference, or biometric storage is implemented. Age estimation remains disabled and out of this prototype slice. See [privacy and limitations](docs/privacy_and_limitations.md), [architecture](docs/architecture.md), and [PLAN.md](PLAN.md).
