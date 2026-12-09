from pathlib import Path

import cv2
import numpy as np
import pytest

from visitor_analytics.video_reader import InvalidVideoError, VideoReader, VideoReaderError


@pytest.fixture()
def synthetic_video(tmp_path: Path) -> Path:
    path = tmp_path / "synthetic.avi"
    width, height, fps, frame_count = 64, 48, 10.0, 12
    writer = cv2.VideoWriter(
        str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (width, height)
    )
    if not writer.isOpened():
        pytest.fail("OpenCV test environment cannot create an MJPG fixture")
    for index in range(frame_count):
        frame = np.full((height, width, 3), index * 10, dtype=np.uint8)
        writer.write(frame)
    writer.release()
    return path


def test_extracts_video_metadata(synthetic_video: Path) -> None:
    with VideoReader(synthetic_video) as reader:
        metadata = reader.metadata

    assert metadata.width == 64
    assert metadata.height == 48
    assert metadata.fps == pytest.approx(10.0)
    assert metadata.frame_count == 12
    assert metadata.duration_seconds == pytest.approx(1.2)


def test_sampling_resizing_and_source_timestamps(synthetic_video: Path) -> None:
    with VideoReader(
        synthetic_video, sample_every_n_frames=3, resize_to=(32, 24)
    ) as reader:
        frames = list(reader.frames())

    assert [frame.frame_index for frame in frames] == [0, 3, 6, 9]
    assert [frame.timestamp_seconds for frame in frames] == pytest.approx(
        [0.0, 0.3, 0.6, 0.9], abs=0.02
    )
    assert all(frame.image.shape == (24, 32, 3) for frame in frames)
    assert all((frame.source_width, frame.source_height) == (64, 48) for frame in frames)


def test_reader_can_restart_iteration(synthetic_video: Path) -> None:
    with VideoReader(synthetic_video, sample_every_n_frames=5) as reader:
        first = [frame.frame_index for frame in reader.frames()]
        second = [frame.frame_index for frame in reader.frames()]

    assert first == second == [0, 5, 10]


def test_missing_video_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(InvalidVideoError, match="does not exist"):
        VideoReader(tmp_path / "missing.mp4")


def test_invalid_video_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "invalid.mp4"
    path.write_bytes(b"not a video")

    with pytest.raises(InvalidVideoError, match="cannot open"):
        VideoReader(path)


def test_invalid_reader_options_are_rejected(synthetic_video: Path) -> None:
    with pytest.raises(ValueError, match="sample_every_n_frames"):
        VideoReader(synthetic_video, sample_every_n_frames=0)
    with pytest.raises(ValueError, match="resize_to"):
        VideoReader(synthetic_video, resize_to=(0, 10))


def test_closed_reader_cannot_decode(synthetic_video: Path) -> None:
    reader = VideoReader(synthetic_video)
    reader.close()

    with pytest.raises(VideoReaderError, match="closed"):
        next(reader.frames())

