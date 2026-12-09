"""End-to-end video detection, tracking, counting, and annotation pipeline."""

from __future__ import annotations

import csv
import json
import logging
import statistics
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from visitor_analytics.config import AppConfig
from visitor_analytics.counter import CrossingEvent, TrafficCounter, TrafficSummary
from visitor_analytics.detector import PersonDetector, Yolo11PersonDetector
from visitor_analytics.schemas import TrackedPerson
from visitor_analytics.tracker import MultiObjectTracker, UltralyticsByteTracker
from visitor_analytics.video_reader import FrameSource, VideoReader
from visitor_analytics.visualization import AnnotatedVideoWriter, annotate_frame

LOGGER = logging.getLogger(__name__)


class PipelineError(RuntimeError):
    """Raised when processing cannot produce a valid result."""


@dataclass(frozen=True)
class PerformanceSummary:
    processed_frames: int
    source_duration_processed_seconds: float
    wall_time_seconds: float
    processing_fps: float
    average_frame_latency_ms: float
    p50_frame_latency_ms: float
    p95_frame_latency_ms: float


@dataclass(frozen=True)
class PipelineResult:
    traffic: TrafficSummary
    performance: PerformanceSummary
    crossing_events: tuple[CrossingEvent, ...]
    annotated_video_path: Path
    summary_json_path: Path
    events_csv_path: Path


def process_video(
    config: AppConfig,
    *,
    detector: PersonDetector | None = None,
    tracker: MultiObjectTracker | None = None,
    frame_source: FrameSource | None = None,
    max_frames: int | None = None,
) -> PipelineResult:
    """Process one source session and persist prototype outputs."""

    if max_frames is not None and max_frames <= 0:
        raise ValueError("max_frames must be greater than zero")
    counter = TrafficCounter(config.project.source_id, config.counting, config.aggregation)

    owns_source = frame_source is None
    if frame_source is None:
        resize_to = (
            (config.video.resize.width, config.video.resize.height)
            if config.video.resize.enabled
            else None
        )
        frame_source = VideoReader(
            config.video.input_path,
            sample_every_n_frames=config.video.sample_every_n_frames,
            resize_to=resize_to,
            max_consecutive_decode_errors=config.video.max_consecutive_decode_errors,
        )

    metadata = frame_source.metadata
    output_fps = metadata.fps / config.video.sample_every_n_frames
    writer: AnnotatedVideoWriter | None = None
    latencies: list[float] = []
    processed_frames = 0
    first_timestamp: float | None = None
    last_timestamp = 0.0
    wall_start = time.perf_counter()
    try:
        detector = detector or Yolo11PersonDetector(config.detection)
        tracker = tracker or UltralyticsByteTracker(config.tracking)
        tracker.reset()
        for video_frame in frame_source.frames():
            if max_frames is not None and processed_frames >= max_frames:
                break
            frame_start = time.perf_counter()
            display_height, display_width = video_frame.image.shape[:2]
            if writer is None:
                writer = AnnotatedVideoWriter(
                    config.output.annotated_video_path,
                    output_fps,
                    (display_width, display_height),
                )

            detections = detector.detect(video_frame.image)
            display_tracks = tracker.update(detections, video_frame.image)
            source_tracks = _scale_tracks(
                display_tracks,
                video_frame.source_width / display_width,
                video_frame.source_height / display_height,
            )
            snapshot = counter.update(source_tracks, video_frame.timestamp_seconds)
            annotated = annotate_frame(
                video_frame.image,
                display_tracks,
                snapshot,
                config.counting,
                video_frame.timestamp_seconds,
                (video_frame.source_width, video_frame.source_height),
                privacy_blur_upper_body=config.output.privacy_blur_faces,
            )
            writer.write(annotated)
            processed_frames += 1
            if first_timestamp is None:
                first_timestamp = video_frame.timestamp_seconds
            last_timestamp = video_frame.timestamp_seconds
            latencies.append(time.perf_counter() - frame_start)
    finally:
        if writer is not None:
            writer.close()
        if owns_source:
            frame_source.close()

    if processed_frames == 0:
        raise PipelineError("The video source produced no decodable frames")
    wall_time = time.perf_counter() - wall_start
    source_duration = max(0.0, last_timestamp - (first_timestamp or 0.0))
    performance = PerformanceSummary(
        processed_frames=processed_frames,
        source_duration_processed_seconds=source_duration,
        wall_time_seconds=wall_time,
        processing_fps=processed_frames / wall_time if wall_time else 0.0,
        average_frame_latency_ms=statistics.fmean(latencies) * 1000.0,
        p50_frame_latency_ms=_percentile(latencies, 0.50) * 1000.0,
        p95_frame_latency_ms=_percentile(latencies, 0.95) * 1000.0,
    )
    traffic = counter.summary()
    _write_events(config.output.csv_path, counter.events)
    _write_summary(config, metadata, traffic, performance)
    LOGGER.info(
        "Video processing complete: %d frames, %.2f FPS, %d entry, %d exit",
        processed_frames,
        performance.processing_fps,
        traffic.entry_count,
        traffic.exit_count,
    )
    return PipelineResult(
        traffic=traffic,
        performance=performance,
        crossing_events=tuple(counter.events),
        annotated_video_path=config.output.annotated_video_path,
        summary_json_path=config.output.json_path,
        events_csv_path=config.output.csv_path,
    )


def _scale_tracks(
    tracks: list[TrackedPerson], scale_x: float, scale_y: float
) -> list[TrackedPerson]:
    if scale_x == 1.0 and scale_y == 1.0:
        return tracks
    return [track.scaled(scale_x, scale_y) for track in tracks]


def _percentile(values: list[float], quantile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = (len(ordered) - 1) * quantile
    lower = int(index)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = index - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def _write_events(path: Path, events: list[CrossingEvent]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=(
                "source_id",
                "line_id",
                "track_id",
                "direction",
                "timestamp_seconds",
            ),
        )
        writer.writeheader()
        writer.writerows(asdict(event) for event in events)


def _write_summary(
    config: AppConfig, metadata: object, traffic: TrafficSummary, performance: PerformanceSummary
) -> None:
    config.output.json_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source_id": config.project.source_id,
        "source_metadata": asdict(metadata),
        "traffic": asdict(traffic),
        "performance": asdict(performance),
        "semantics": {
            "track_ids": "temporary and local to this processing session",
            "footfall_events": "entry crossing events, not globally unique visitors",
            "dwell_time": "continuous observed duration of temporary tracks",
            "estimated_occupancy": "available only when initial occupancy is configured",
        },
    }
    config.output.json_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

