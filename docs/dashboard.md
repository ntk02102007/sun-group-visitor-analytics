# Dashboard Guide

## Start locally

```bash
source .venv/bin/activate
uv pip install -e '.[analytics]'
streamlit run dashboard/app.py
```

Open `http://127.0.0.1:8501`. To read artifacts from another project root, set `VISITOR_ANALYTICS_ROOT` before starting Streamlit.

## Artifact discovery

The dashboard scans `outputs/*_summary.json`. For each summary it looks for sibling `*_crossing_events.csv` and `*_annotated.mp4` files with the same run prefix. It shows missing optional artifacts as unavailable instead of substituting zero.

The Streamlit process does not run detection or tracking. This keeps presentation failures separate from inference and makes the same dashboard suitable for a later SQLite repository adapter.

## Metric semantics

- **Entry/exit:** measured crossing events inside the selected source-time range.
- **Current visible:** latest ROI-visible count recorded by the processing run; it is not recalculated from filtered events.
- **Peak visible:** maximum ROI-visible count recorded by the processing run.
- **Estimated occupancy:** initial occupancy plus entries minus exits, only when initial occupancy was configured. Otherwise it is unavailable.
- **Footfall:** entry events, not globally unique visitors.
- **Dwell time:** first-to-last observation of a session-local tracking ID, not proof of a persistent identity.

The current prototype summary does not contain a per-frame occupancy time series. Consequently, current and peak visible occupancy are full-run values even when the crossing-event time filter changes. The interface labels this distinction.

## Demographic data

Demographic data must be aggregate and authorized. Upload a CSV with:

```text
dimension,category,count,status,source
age_group,25-34,42,estimated,authorized-evaluation
nationality,Vietnam,120,measured,authorized-ticketing
```

Allowed dimensions are `age_group` and `nationality`. Allowed statuses are `measured`, `estimated`, and `synthetic`. Enable the authorization checkbox before upload. Never include track IDs, face images, biometric templates, or person-level ticket records.

The built-in synthetic nationality fixture is disabled by default, clearly labeled, and cannot be joined to CCTV observations. Nationality is never inferred from appearance.

## Video playback and exports

If the annotated MP4 codec is unsuitable for browsers, the app creates `outputs/.dashboard_cache/<run>_h264.mp4` with H.264 video, YUV420p pixel format, and fast-start metadata. The original output is preserved. Cache files are ignored by Git through the existing `outputs/` rule.

The export tab provides filtered raw crossing events and the currently selected interval aggregation. Exports reflect the active source-time filter.

## Current limitations

- The airport demonstration is a partial 300-frame run out of 9,458 source frames.
- Counting line and ROI geometry are provisional and need camera-specific calibration.
- No ground-truth annotations exist, so the dashboard does not claim detection, tracking, or counting accuracy.
- SQLite-backed historical queries and per-frame occupancy series remain Milestone 4 work.
- Age is unavailable until an approved model, license, representative ground truth, and privacy review are completed.

