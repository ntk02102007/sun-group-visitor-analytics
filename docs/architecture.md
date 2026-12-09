# Architecture

## Design goals

The MVP is a local, batch-first system whose boundaries also suit a future live source. It favors explicit typed records, source timestamps, configuration-driven geometry, replaceable model adapters, and aggregate persistence. The pipeline must not create persistent identities.

## Planned data flow

```text
Local MP4 / future authorized RTSP
              |
              v
        FrameSource interface
              |
              v
  PersonDetector -> TrackManager -> Counter
                                      |
                                      v
                             events + observations
                                      |
                                      v
                         Aggregator -> Storage
                              |            |
                              +------> Dashboard

Frame + transient detections/tracks -> AnnotatedVideoWriter
Authorized external aggregate demographics -> Dashboard only
```

Milestones 1–3 implement `FrameSource`, the local `VideoReader`, configuration, YOLO11 person detection, an Ultralytics ByteTrack adapter, finite-line/ROI counting, annotation, prototype CSV/JSON output, and CLI orchestration. The dashboard consumes those artifact records rather than OpenCV or Ultralytics internals. SQLite-backed aggregation remains Milestone 4.

## Component boundaries

- **Configuration:** immutable dataclasses loaded from YAML, including all paths, thresholds, line direction, ROIs, intervals, and privacy switches. Relative paths resolve from the project root.
- **Video input:** yields a frame image, zero-based source frame index, and source-media timestamp. `FrameSource` is deliberately small so an authorized RTSP implementation can be introduced without changing downstream analytics.
- **Detection (implemented):** maps frames to COCO person-only boxes and confidence scores. Ultralytics details remain inside its adapter.
- **Tracking (implemented):** maps detections to session-local ByteTrack observations. Tracker histories are bounded and never become cross-session identities.
- **Counting (implemented):** owns finite-line side state, hysteresis, cooldown, ROI membership, crossing events, configurable interval/hour peaks, and first-to-last observed track duration.
- **Aggregation/storage (Milestone 4):** converts observations/events into explicit time windows and writes through a repository interface. SQLite is the first implementation; schemas will avoid raw frames and unnecessary PII.
- **Dashboard (implemented for artifact-backed MVP):** discovers processing summaries, crossing events, and annotated videos; applies source-time and interval filters; renders Plotly analytics; accepts only authorized aggregate demographics; and creates a cached H.264 playback copy when required. It does not run inference in the Streamlit process.
- **Demographics (Milestone 6):** optional age groups are aggregate, uncertainty-aware, and disabled by default. Nationality is accepted only as authorized external aggregate data, never inferred from imagery.

## Time and coordinate conventions

- Offline timestamps are seconds from the start of the source media. Wall-clock processing time is reserved for performance telemetry.
- Frame indexes are zero-based.
- Geometry is configured in source-image pixel coordinates. If inference uses resized frames, results must be transformed back to source coordinates before counting and annotation.
- Aggregation intervals are half-open: `[start, end)`. This will be enforced in Milestone 4.

## Failure handling

- Missing/unopenable sources and invalid metadata raise domain exceptions with paths and reasons.
- A small number of corrupted frames can be skipped; consecutive failures above the configured threshold stop the run rather than silently producing misleading analytics.
- Missing optional demographic data must be shown as unavailable, not as zero.
- Output resources are always released. Transactional finalization of partial outputs remains a Milestone 4 improvement.

## Deployment evolution

The initial pipeline runs in one process for reproducibility and ease of debugging. A future authorized RTSP adapter can add reconnect and stream timestamp policies behind `FrameSource`. If load requires it, capture, inference, and persistence can later be separated with bounded queues. That complexity is intentionally deferred until measurements justify it.

