"""Testable data loading and aggregation for the Streamlit dashboard."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

import numpy as np
import pandas as pd


class DashboardDataError(ValueError):
    """Raised when an analytics artifact is missing or malformed."""


@dataclass(frozen=True)
class RunArtifacts:
    run_id: str
    source_id: str
    summary_path: Path
    events_path: Path | None
    video_path: Path | None
    summary: dict[str, Any]

    @property
    def traffic(self) -> dict[str, Any]:
        return dict(self.summary.get("traffic", {}))

    @property
    def performance(self) -> dict[str, Any]:
        return dict(self.summary.get("performance", {}))

    @property
    def metadata(self) -> dict[str, Any]:
        return dict(self.summary.get("source_metadata", {}))

    @property
    def processed_duration_seconds(self) -> float:
        return float(self.performance.get("source_duration_processed_seconds", 0.0))

    @property
    def completion_ratio(self) -> float | None:
        total_frames = int(self.metadata.get("frame_count", 0) or 0)
        processed_frames = int(self.performance.get("processed_frames", 0) or 0)
        if total_frames <= 0:
            return None
        return min(1.0, processed_frames / total_frames)


EVENT_COLUMNS = (
    "source_id",
    "line_id",
    "track_id",
    "direction",
    "timestamp_seconds",
)
DEMOGRAPHIC_COLUMNS = ("dimension", "category", "count", "status", "source")
ALLOWED_DEMOGRAPHIC_DIMENSIONS = {"age_group", "nationality"}
ALLOWED_DATA_STATUSES = {"measured", "estimated", "synthetic"}


def discover_runs(outputs_directory: str | Path) -> list[RunArtifacts]:
    """Discover valid summary files and their conventional sibling artifacts."""

    outputs = Path(outputs_directory)
    if not outputs.is_dir():
        return []
    runs: list[RunArtifacts] = []
    for summary_path in sorted(outputs.glob("*_summary.json")):
        try:
            summary = _read_summary(summary_path)
        except DashboardDataError:
            continue
        prefix = summary_path.name.removesuffix("_summary.json")
        events_candidate = outputs / f"{prefix}_crossing_events.csv"
        video_candidate = outputs / f"{prefix}_annotated.mp4"
        runs.append(
            RunArtifacts(
                run_id=prefix,
                source_id=str(summary["source_id"]),
                summary_path=summary_path,
                events_path=events_candidate if events_candidate.is_file() else None,
                video_path=video_candidate if video_candidate.is_file() else None,
                summary=summary,
            )
        )
    return sorted(runs, key=lambda run: run.summary_path.stat().st_mtime, reverse=True)


def load_events(path: str | Path | None) -> pd.DataFrame:
    if path is None:
        return pd.DataFrame(columns=EVENT_COLUMNS)
    event_path = Path(path)
    if not event_path.is_file():
        return pd.DataFrame(columns=EVENT_COLUMNS)
    frame = pd.read_csv(event_path)
    missing = set(EVENT_COLUMNS) - set(frame.columns)
    if missing:
        raise DashboardDataError(
            f"Crossing event file is missing columns: {sorted(missing)}"
        )
    frame = frame.loc[:, EVENT_COLUMNS].copy()
    frame["timestamp_seconds"] = pd.to_numeric(
        frame["timestamp_seconds"], errors="raise"
    )
    frame["track_id"] = pd.to_numeric(frame["track_id"], errors="raise").astype(int)
    frame["direction"] = frame["direction"].astype(str).str.lower()
    invalid = set(frame["direction"]) - {"entry", "exit"}
    if invalid:
        raise DashboardDataError(f"Unsupported crossing directions: {sorted(invalid)}")
    return frame.sort_values("timestamp_seconds").reset_index(drop=True)


def filter_events(
    events: pd.DataFrame, start_seconds: float, end_seconds: float
) -> pd.DataFrame:
    if start_seconds < 0 or end_seconds < start_seconds:
        raise DashboardDataError("Invalid dashboard time range")
    if events.empty:
        return events.copy()
    mask = events["timestamp_seconds"].between(
        float(start_seconds), float(end_seconds), inclusive="both"
    )
    return events.loc[mask].copy().reset_index(drop=True)


def aggregate_traffic(
    events: pd.DataFrame,
    interval_minutes: int,
    start_seconds: float,
    end_seconds: float,
) -> pd.DataFrame:
    """Aggregate entry/exit events into source-relative, fixed time windows."""

    if interval_minutes not in {1, 5, 15, 60}:
        raise DashboardDataError("Interval must be 1, 5, 15, or 60 minutes")
    if start_seconds < 0 or end_seconds < start_seconds:
        raise DashboardDataError("Invalid dashboard time range")
    interval_seconds = interval_minutes * 60
    first_bucket = int(start_seconds // interval_seconds) * interval_seconds
    last_bucket = int(end_seconds // interval_seconds) * interval_seconds
    bucket_starts = np.arange(
        first_bucket, last_bucket + interval_seconds, interval_seconds, dtype=float
    )
    result = pd.DataFrame({"interval_start_seconds": bucket_starts})
    result["interval_end_seconds"] = result["interval_start_seconds"] + interval_seconds

    filtered = filter_events(events, start_seconds, end_seconds)
    if not filtered.empty:
        working = filtered.copy()
        working["interval_start_seconds"] = (
            np.floor(working["timestamp_seconds"] / interval_seconds) * interval_seconds
        )
        grouped = (
            working.groupby(["interval_start_seconds", "direction"])
            .size()
            .unstack(fill_value=0)
            .reset_index()
        )
        grouped = grouped.rename(
            columns={"entry": "entry_count", "exit": "exit_count"}
        )
        result = result.merge(grouped, on="interval_start_seconds", how="left")

    for column in ("entry_count", "exit_count"):
        if column not in result:
            result[column] = 0
        result[column] = result[column].fillna(0).astype(int)
    result["total_traffic"] = result["entry_count"] + result["exit_count"]
    result["flow_rate_per_minute"] = result["total_traffic"] / interval_minutes
    result["interval_label"] = result["interval_start_seconds"].map(format_elapsed)
    return result


def peak_periods(aggregated: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    if limit <= 0:
        raise DashboardDataError("Peak period limit must be positive")
    if aggregated.empty:
        return aggregated.copy()
    columns = [
        "interval_label",
        "entry_count",
        "exit_count",
        "total_traffic",
        "flow_rate_per_minute",
    ]
    return (
        aggregated.loc[aggregated["total_traffic"] > 0, columns]
        .sort_values(
            ["total_traffic", "entry_count", "interval_label"],
            ascending=[False, False, True],
        )
        .head(limit)
        .reset_index(drop=True)
    )


def load_demographics(source: str | Path | IO[str] | IO[bytes]) -> pd.DataFrame:
    try:
        frame = pd.read_csv(source)
    except Exception as exc:
        raise DashboardDataError(f"Cannot read demographic CSV: {exc}") from exc
    missing = set(DEMOGRAPHIC_COLUMNS) - set(frame.columns)
    if missing:
        raise DashboardDataError(
            f"Demographic CSV is missing columns: {sorted(missing)}"
        )
    frame = frame.loc[:, DEMOGRAPHIC_COLUMNS].copy()
    frame["dimension"] = frame["dimension"].astype(str).str.strip().str.lower()
    frame["category"] = frame["category"].astype(str).str.strip()
    frame["status"] = frame["status"].astype(str).str.strip().str.lower()
    frame["source"] = frame["source"].astype(str).str.strip()
    frame["count"] = pd.to_numeric(frame["count"], errors="raise")
    if (frame["count"] < 0).any():
        raise DashboardDataError("Demographic counts cannot be negative")
    invalid_dimensions = set(frame["dimension"]) - ALLOWED_DEMOGRAPHIC_DIMENSIONS
    invalid_statuses = set(frame["status"]) - ALLOWED_DATA_STATUSES
    if invalid_dimensions:
        raise DashboardDataError(
            f"Unsupported demographic dimensions: {sorted(invalid_dimensions)}"
        )
    if invalid_statuses:
        raise DashboardDataError(
            f"Unsupported demographic statuses: {sorted(invalid_statuses)}"
        )
    if (frame["category"] == "").any() or (frame["source"] == "").any():
        raise DashboardDataError("Demographic category and source must be non-empty")
    return frame.reset_index(drop=True)


def synthetic_nationality_data() -> pd.DataFrame:
    """Return dashboard-only aggregate demo data unrelated to video tracks."""

    return pd.DataFrame(
        {
            "dimension": ["nationality"] * 5,
            "category": ["Vietnam", "South Korea", "China", "Europe", "Other"],
            "count": [48, 22, 14, 9, 7],
            "status": ["synthetic"] * 5,
            "source": ["Dashboard demonstration only — not linked to CCTV"] * 5,
        }
    )


def demographic_template_csv() -> bytes:
    example = pd.DataFrame(
        [
            {
                "dimension": "age_group",
                "category": "25–34",
                "count": 0,
                "status": "estimated",
                "source": "Replace with authorized aggregate source",
            },
            {
                "dimension": "nationality",
                "category": "Vietnam",
                "count": 0,
                "status": "measured",
                "source": "Replace with authorized ticketing/survey source",
            },
        ]
    )
    return example.to_csv(index=False).encode("utf-8")


def format_elapsed(seconds: float) -> str:
    whole = max(0, int(seconds))
    hours, remainder = divmod(whole, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _read_summary(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DashboardDataError(f"Cannot read summary {path}: {exc}") from exc
    required = {"source_id", "source_metadata", "traffic", "performance"}
    missing = required - set(payload)
    if missing:
        raise DashboardDataError(
            f"Summary {path.name} is missing fields: {sorted(missing)}"
        )
    return payload

