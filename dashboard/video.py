"""Browser-compatible annotated-video preparation."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BrowserVideo:
    path: Path
    transcoded: bool
    error: str | None = None


def ensure_browser_video(source: str | Path, cache_directory: str | Path) -> BrowserVideo:
    """Return an H.264/fast-start MP4, caching by source name and modification time."""

    source_path = Path(source).resolve()
    if not source_path.is_file():
        return BrowserVideo(source_path, False, "Annotated video file does not exist")
    cache = Path(cache_directory)
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / f"{source_path.stem}_h264.mp4"
    if (
        target.is_file()
        and target.stat().st_size > 0
        and target.stat().st_mtime >= source_path.stat().st_mtime
    ):
        return BrowserVideo(target, True)

    temporary = target.with_suffix(".transcoding.mp4")
    try:
        import imageio_ffmpeg

        executable = imageio_ffmpeg.get_ffmpeg_exe()
        completed = subprocess.run(
            [
                executable,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(source_path),
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(temporary),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0 or not temporary.is_file():
            message = completed.stderr.strip() or "FFmpeg returned no output"
            return BrowserVideo(source_path, False, message)
        os.replace(temporary, target)
        return BrowserVideo(target, True)
    except Exception as exc:
        return BrowserVideo(source_path, False, str(exc))
    finally:
        if temporary.exists():
            temporary.unlink()

