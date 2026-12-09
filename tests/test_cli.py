from pathlib import Path

from visitor_analytics.cli import main


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_validate_default_config() -> None:
    exit_code = main(
        [
            "validate-config",
            "--config",
            str(PROJECT_ROOT / "configs/default.yaml"),
        ]
    )

    assert exit_code == 0


def test_validate_missing_config_returns_nonzero(tmp_path: Path) -> None:
    assert main(["validate-config", "--config", str(tmp_path / "missing.yaml")]) == 2


def test_inspect_missing_video_returns_nonzero() -> None:
    exit_code = main(
        [
            "inspect-video",
            "--config",
            str(PROJECT_ROOT / "configs/default.yaml"),
        ]
    )

    assert exit_code == 3


def test_process_missing_video_fails_before_model_initialization() -> None:
    exit_code = main(
        [
            "process",
            "--config",
            str(PROJECT_ROOT / "configs/default.yaml"),
            "--max-frames",
            "1",
        ]
    )

    assert exit_code == 4

