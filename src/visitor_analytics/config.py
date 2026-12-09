"""Typed YAML configuration with explicit validation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import yaml


class ConfigError(ValueError):
    """Raised when a configuration file is missing, malformed, or invalid."""


@dataclass(frozen=True)
class ProjectConfig:
    source_id: str
    log_level: str = "INFO"
    random_seed: int = 42


@dataclass(frozen=True)
class ResizeConfig:
    enabled: bool = False
    width: int = 1280
    height: int = 720


@dataclass(frozen=True)
class VideoConfig:
    input_path: Path
    sample_every_n_frames: int = 1
    resize: ResizeConfig = ResizeConfig()
    max_consecutive_decode_errors: int = 5


@dataclass(frozen=True)
class DetectionConfig:
    model: str = "yolo11n.pt"
    confidence_threshold: float = 0.25
    iou_threshold: float = 0.70
    image_size: int = 640
    device: str = "auto"


@dataclass(frozen=True)
class TrackingConfig:
    track_high_threshold: float = 0.25
    track_low_threshold: float = 0.10
    new_track_threshold: float = 0.25
    track_buffer_frames: int = 30
    match_threshold: float = 0.80
    fuse_score: bool = True
    trajectory_history_length: int = 30


@dataclass(frozen=True)
class CountingLineConfig:
    id: str
    start: tuple[int, int]
    end: tuple[int, int]
    entry_direction: str


@dataclass(frozen=True)
class RoiConfig:
    id: str
    points: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class CountingConfig:
    lines: tuple[CountingLineConfig, ...]
    rois: tuple[RoiConfig, ...]
    crossing_cooldown_seconds: float = 2.0
    line_hysteresis_pixels: float = 8.0


@dataclass(frozen=True)
class AggregationConfig:
    interval_minutes: int = 1
    initial_occupancy: int | None = None


@dataclass(frozen=True)
class OutputConfig:
    annotated_video_path: Path
    database_path: Path
    csv_path: Path
    json_path: Path
    privacy_blur_faces: bool = False


@dataclass(frozen=True)
class DemographicsConfig:
    age_estimation_enabled: bool = False
    external_nationality_data_path: Path | None = None
    synthetic_demo_data_enabled: bool = False


@dataclass(frozen=True)
class AppConfig:
    project_root: Path
    project: ProjectConfig
    video: VideoConfig
    detection: DetectionConfig
    tracking: TrackingConfig
    counting: CountingConfig
    aggregation: AggregationConfig
    output: OutputConfig
    demographics: DemographicsConfig


_VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
_VALID_DIRECTIONS = {"negative_to_positive", "positive_to_negative"}
_VALID_INTERVALS = {1, 5, 15, 60}


def load_config(path: str | Path) -> AppConfig:
    """Load and validate YAML, resolving relative paths from the project root.

    The project root is the parent of the configuration directory. For the
    standard ``configs/default.yaml`` layout this makes paths independent of
    the caller's current working directory.
    """

    config_path = Path(path).expanduser().resolve()
    if not config_path.is_file():
        raise ConfigError(f"Configuration file does not exist: {config_path}")

    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"Cannot read YAML configuration {config_path}: {exc}") from exc

    root = _mapping(raw, "configuration")
    project_root = config_path.parent.parent

    project_raw = _section(root, "project")
    source_id = _non_empty_string(project_raw.get("source_id"), "project.source_id")
    log_level = str(project_raw.get("log_level", "INFO")).upper()
    if log_level not in _VALID_LOG_LEVELS:
        raise ConfigError(
            f"project.log_level must be one of {sorted(_VALID_LOG_LEVELS)}"
        )
    random_seed = _integer(project_raw.get("random_seed", 42), "project.random_seed")
    project = ProjectConfig(source_id, log_level, random_seed)

    video_raw = _section(root, "video")
    resize_raw = _mapping(video_raw.get("resize", {}), "video.resize")
    resize = ResizeConfig(
        enabled=_boolean(resize_raw.get("enabled", False), "video.resize.enabled"),
        width=_positive_integer(resize_raw.get("width", 1280), "video.resize.width"),
        height=_positive_integer(resize_raw.get("height", 720), "video.resize.height"),
    )
    video = VideoConfig(
        input_path=_resolve_path(
            project_root,
            _non_empty_string(video_raw.get("input_path"), "video.input_path"),
        ),
        sample_every_n_frames=_positive_integer(
            video_raw.get("sample_every_n_frames", 1),
            "video.sample_every_n_frames",
        ),
        resize=resize,
        max_consecutive_decode_errors=_positive_integer(
            video_raw.get("max_consecutive_decode_errors", 5),
            "video.max_consecutive_decode_errors",
        ),
    )

    detection_raw = _section(root, "detection")
    confidence_threshold = _probability(
        detection_raw.get("confidence_threshold", 0.25),
        "detection.confidence_threshold",
    )
    iou_threshold = _probability(
        detection_raw.get("iou_threshold", 0.70), "detection.iou_threshold"
    )
    device = _non_empty_string(detection_raw.get("device", "auto"), "detection.device")
    detection = DetectionConfig(
        model=_non_empty_string(detection_raw.get("model", "yolo11n.pt"), "detection.model"),
        confidence_threshold=confidence_threshold,
        iou_threshold=iou_threshold,
        image_size=_positive_integer(
            detection_raw.get("image_size", 640), "detection.image_size"
        ),
        device=device,
    )

    tracking_raw = _section(root, "tracking")
    track_high = _probability(
        tracking_raw.get("track_high_threshold", 0.25),
        "tracking.track_high_threshold",
    )
    track_low = _probability(
        tracking_raw.get("track_low_threshold", 0.10),
        "tracking.track_low_threshold",
    )
    new_track = _probability(
        tracking_raw.get("new_track_threshold", 0.25),
        "tracking.new_track_threshold",
    )
    if track_low > track_high:
        raise ConfigError(
            "tracking.track_low_threshold must be less than or equal to "
            "tracking.track_high_threshold"
        )
    tracking = TrackingConfig(
        track_high_threshold=track_high,
        track_low_threshold=track_low,
        new_track_threshold=new_track,
        track_buffer_frames=_positive_integer(
            tracking_raw.get("track_buffer_frames", 30),
            "tracking.track_buffer_frames",
        ),
        match_threshold=_probability(
            tracking_raw.get("match_threshold", 0.80), "tracking.match_threshold"
        ),
        fuse_score=_boolean(tracking_raw.get("fuse_score", True), "tracking.fuse_score"),
        trajectory_history_length=_positive_integer(
            tracking_raw.get("trajectory_history_length", 30),
            "tracking.trajectory_history_length",
        ),
    )

    counting_raw = _section(root, "counting")
    lines_raw = _sequence(counting_raw.get("lines", []), "counting.lines")
    lines = tuple(_parse_line(item, index) for index, item in enumerate(lines_raw))
    rois_raw = _sequence(counting_raw.get("rois", []), "counting.rois")
    rois = tuple(_parse_roi(item, index) for index, item in enumerate(rois_raw))
    _unique_ids([line.id for line in lines], "counting.lines")
    _unique_ids([roi.id for roi in rois], "counting.rois")
    cooldown = _non_negative_number(
        counting_raw.get("crossing_cooldown_seconds", 2.0),
        "counting.crossing_cooldown_seconds",
    )
    hysteresis = _non_negative_number(
        counting_raw.get("line_hysteresis_pixels", 8.0),
        "counting.line_hysteresis_pixels",
    )
    counting = CountingConfig(lines, rois, cooldown, hysteresis)

    aggregation_raw = _section(root, "aggregation")
    interval = _integer(
        aggregation_raw.get("interval_minutes", 1), "aggregation.interval_minutes"
    )
    if interval not in _VALID_INTERVALS:
        raise ConfigError(
            f"aggregation.interval_minutes must be one of {sorted(_VALID_INTERVALS)}"
        )
    initial_raw = aggregation_raw.get("initial_occupancy")
    initial_occupancy = (
        None
        if initial_raw is None
        else _non_negative_integer(initial_raw, "aggregation.initial_occupancy")
    )
    aggregation = AggregationConfig(interval, initial_occupancy)

    output_raw = _section(root, "output")
    output = OutputConfig(
        annotated_video_path=_required_resolved_path(
            project_root, output_raw, "annotated_video_path", "output"
        ),
        database_path=_required_resolved_path(
            project_root, output_raw, "database_path", "output"
        ),
        csv_path=_required_resolved_path(project_root, output_raw, "csv_path", "output"),
        json_path=_required_resolved_path(project_root, output_raw, "json_path", "output"),
        privacy_blur_faces=_boolean(
            output_raw.get("privacy_blur_faces", False),
            "output.privacy_blur_faces",
        ),
    )

    demographics_raw = _section(root, "demographics")
    external_path_raw = demographics_raw.get("external_nationality_data_path")
    external_path = (
        None
        if external_path_raw is None
        else _resolve_path(
            project_root,
            _non_empty_string(
                external_path_raw, "demographics.external_nationality_data_path"
            ),
        )
    )
    demographics = DemographicsConfig(
        age_estimation_enabled=_boolean(
            demographics_raw.get("age_estimation_enabled", False),
            "demographics.age_estimation_enabled",
        ),
        external_nationality_data_path=external_path,
        synthetic_demo_data_enabled=_boolean(
            demographics_raw.get("synthetic_demo_data_enabled", False),
            "demographics.synthetic_demo_data_enabled",
        ),
    )

    return AppConfig(
        project_root=project_root,
        project=project,
        video=video,
        detection=detection,
        tracking=tracking,
        counting=counting,
        aggregation=aggregation,
        output=output,
        demographics=demographics,
    )


def _parse_line(value: Any, index: int) -> CountingLineConfig:
    field = f"counting.lines[{index}]"
    item = _mapping(value, field)
    start = _point(item.get("start"), f"{field}.start")
    end = _point(item.get("end"), f"{field}.end")
    if start == end:
        raise ConfigError(f"{field} start and end must differ")
    direction = _non_empty_string(item.get("entry_direction"), f"{field}.entry_direction")
    if direction not in _VALID_DIRECTIONS:
        raise ConfigError(f"{field}.entry_direction must be one of {sorted(_VALID_DIRECTIONS)}")
    return CountingLineConfig(
        id=_non_empty_string(item.get("id"), f"{field}.id"),
        start=start,
        end=end,
        entry_direction=direction,
    )


def _parse_roi(value: Any, index: int) -> RoiConfig:
    field = f"counting.rois[{index}]"
    item = _mapping(value, field)
    points_raw = _sequence(item.get("points"), f"{field}.points")
    if len(points_raw) < 3:
        raise ConfigError(f"{field}.points must contain at least three points")
    return RoiConfig(
        id=_non_empty_string(item.get("id"), f"{field}.id"),
        points=tuple(_point(point, f"{field}.points") for point in points_raw),
    )


def _section(root: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    if name not in root:
        raise ConfigError(f"Missing required configuration section: {name}")
    return _mapping(root[name], name)


def _mapping(value: Any, field: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ConfigError(f"{field} must be a mapping")
    return value


def _sequence(value: Any, field: str) -> Sequence[Any]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise ConfigError(f"{field} must be a list")
    return value


def _non_empty_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{field} must be a non-empty string")
    return value.strip()


def _boolean(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise ConfigError(f"{field} must be true or false")
    return value


def _integer(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{field} must be an integer")
    return value


def _positive_integer(value: Any, field: str) -> int:
    result = _integer(value, field)
    if result <= 0:
        raise ConfigError(f"{field} must be greater than zero")
    return result


def _non_negative_integer(value: Any, field: str) -> int:
    result = _integer(value, field)
    if result < 0:
        raise ConfigError(f"{field} must be zero or greater")
    return result


def _non_negative_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{field} must be a number")
    result = float(value)
    if result < 0:
        raise ConfigError(f"{field} must be zero or greater")
    return result


def _probability(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{field} must be a number")
    result = float(value)
    if not 0.0 <= result <= 1.0:
        raise ConfigError(f"{field} must be between zero and one")
    return result


def _point(value: Any, field: str) -> tuple[int, int]:
    sequence = _sequence(value, field)
    if len(sequence) != 2:
        raise ConfigError(f"{field} must contain exactly two integer coordinates")
    return (_integer(sequence[0], field), _integer(sequence[1], field))


def _unique_ids(values: Sequence[str], field: str) -> None:
    if len(values) != len(set(values)):
        raise ConfigError(f"{field} IDs must be unique")


def _resolve_path(project_root: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (project_root / path).resolve()


def _required_resolved_path(
    project_root: Path, values: Mapping[str, Any], key: str, section: str
) -> Path:
    return _resolve_path(
        project_root,
        _non_empty_string(values.get(key), f"{section}.{key}"),
    )

