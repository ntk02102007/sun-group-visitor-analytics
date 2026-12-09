from pathlib import Path

from dashboard.video import ensure_browser_video


def test_missing_video_returns_actionable_error(tmp_path: Path) -> None:
    result = ensure_browser_video(tmp_path / "missing.mp4", tmp_path / "cache")

    assert result.transcoded is False
    assert result.error == "Annotated video file does not exist"


def test_fresh_cached_video_is_reused(tmp_path: Path) -> None:
    source = tmp_path / "annotated.mp4"
    source.write_bytes(b"source")
    cache = tmp_path / "cache"
    cache.mkdir()
    target = cache / "annotated_h264.mp4"
    target.write_bytes(b"cached")
    source.touch()
    target.touch()

    result = ensure_browser_video(source, cache)

    assert result.path == target
    assert result.transcoded is True
    assert result.error is None

