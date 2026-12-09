from pathlib import Path

import pytest
import yaml

from visitor_analytics.config import ConfigError, load_config


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_default_config_loads_and_resolves_project_paths() -> None:
    config = load_config(PROJECT_ROOT / "configs/default.yaml")

    assert config.project.source_id == "demo-video"
    assert config.video.input_path == PROJECT_ROOT / "data/raw/input_video.mp4"
    assert config.video.sample_every_n_frames == 1
    assert config.detection.model == "yolo11n.pt"
    assert config.detection.confidence_threshold == 0.25
    assert config.tracking.track_buffer_frames == 30
    assert config.counting.lines[0].start == (320, 360)
    assert config.aggregation.interval_minutes == 1
    assert config.demographics.age_estimation_enabled is False


def test_missing_config_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="does not exist"):
        load_config(tmp_path / "missing.yaml")


def test_invalid_sampling_interval_is_rejected(tmp_path: Path) -> None:
    raw = yaml.safe_load((PROJECT_ROOT / "configs/default.yaml").read_text())
    raw["video"]["sample_every_n_frames"] = 0
    config_dir = tmp_path / "configs"
    config_dir.mkdir()
    path = config_dir / "invalid.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")

    with pytest.raises(ConfigError, match="sample_every_n_frames"):
        load_config(path)


def test_invalid_counting_geometry_is_rejected(tmp_path: Path) -> None:
    raw = yaml.safe_load((PROJECT_ROOT / "configs/default.yaml").read_text())
    raw["counting"]["lines"][0]["end"] = raw["counting"]["lines"][0]["start"]
    config_dir = tmp_path / "configs"
    config_dir.mkdir()
    path = config_dir / "invalid.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")

    with pytest.raises(ConfigError, match="start and end must differ"):
        load_config(path)


def test_invalid_tracking_threshold_order_is_rejected(tmp_path: Path) -> None:
    raw = yaml.safe_load((PROJECT_ROOT / "configs/default.yaml").read_text())
    raw["tracking"]["track_low_threshold"] = 0.9
    raw["tracking"]["track_high_threshold"] = 0.2
    config_dir = tmp_path / "configs"
    config_dir.mkdir()
    path = config_dir / "invalid.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")

    with pytest.raises(ConfigError, match="track_low_threshold"):
        load_config(path)


@pytest.mark.parametrize("interval", [1, 5, 15, 60])
def test_supported_aggregation_intervals(interval: int, tmp_path: Path) -> None:
    raw = yaml.safe_load((PROJECT_ROOT / "configs/default.yaml").read_text())
    raw["aggregation"]["interval_minutes"] = interval
    config_dir = tmp_path / "configs"
    config_dir.mkdir()
    path = config_dir / "valid.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")

    assert load_config(path).aggregation.interval_minutes == interval

