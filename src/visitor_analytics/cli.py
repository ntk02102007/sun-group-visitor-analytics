"""Milestone 1 command-line utilities."""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict
from pathlib import Path
from typing import Sequence

from visitor_analytics.config import ConfigError, load_config
from visitor_analytics.logging_utils import configure_logging
from visitor_analytics.video_reader import VideoReader, VideoReaderError

LOGGER = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="visitor-analytics")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate-config", help="Validate YAML settings")
    validate.add_argument("--config", type=Path, default=Path("configs/default.yaml"))

    inspect_video = subparsers.add_parser("inspect-video", help="Print video metadata")
    inspect_video.add_argument("--config", type=Path, default=Path("configs/default.yaml"))

    process = subparsers.add_parser(
        "process", help="Detect, track, count, and annotate one local video"
    )
    process.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    process.add_argument(
        "--max-frames",
        type=int,
        default=None,
        help="Optional smoke-test limit; omitted processes the entire video",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        configure_logging("ERROR")
        LOGGER.error("Configuration validation failed: %s", exc)
        return 2

    configure_logging(config.project.log_level)
    if args.command == "validate-config":
        LOGGER.info("Configuration is valid: %s", Path(args.config).resolve())
        return 0


    if args.command == "process":
        try:
            from visitor_analytics.detector import DetectorError
            from visitor_analytics.pipeline import PipelineError, process_video
            from visitor_analytics.tracker import TrackerError
            from visitor_analytics.visualization import VideoWriterError

            result = process_video(config, max_frames=args.max_frames)
            LOGGER.info(
                "Artifacts: video=%s summary=%s events=%s",
                result.annotated_video_path,
                result.summary_json_path,
                result.events_csv_path,
            )
            return 0
        except (
            DetectorError,
            TrackerError,
            PipelineError,
            VideoReaderError,
            VideoWriterError,
            ValueError,
        ) as exc:
            LOGGER.error("Video processing failed: %s", exc)
            return 4

    resize_to = (
        (config.video.resize.width, config.video.resize.height)
        if config.video.resize.enabled
        else None
    )
    try:
        with VideoReader(
            config.video.input_path,
            sample_every_n_frames=config.video.sample_every_n_frames,
            resize_to=resize_to,
            max_consecutive_decode_errors=config.video.max_consecutive_decode_errors,
        ) as reader:
            print(json.dumps(asdict(reader.metadata), indent=2))
    except VideoReaderError as exc:
        LOGGER.error("Video inspection failed: %s", exc)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

