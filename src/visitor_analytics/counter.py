"""ROI visibility and debounced finite-line traffic counting."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Literal

from visitor_analytics.config import (
    AggregationConfig,
    CountingConfig,
    CountingLineConfig,
)
from visitor_analytics.geometry import (
    classify_line_side,
    point_in_polygon,
    segments_intersect,
)
from visitor_analytics.schemas import TrackedPerson

Direction = Literal["entry", "exit"]


@dataclass(frozen=True)
class CrossingEvent:
    source_id: str
    line_id: str
    track_id: int
    direction: Direction
    timestamp_seconds: float


@dataclass(frozen=True)
class TrafficSnapshot:
    timestamp_seconds: float
    entry_count: int
    exit_count: int
    visible_by_roi: dict[str, int]
    visible_people: int
    estimated_occupancy: int | None
    footfall_events: int
    crossing_events: int


@dataclass(frozen=True)
class PeakInterval:
    start_seconds: float
    end_seconds: float
    crossing_events: int


@dataclass(frozen=True)
class TrafficSummary:
    entry_count: int
    exit_count: int
    footfall_events: int
    crossing_events: int
    observed_track_ids: int
    current_visible_people: int
    peak_visible_people: int
    estimated_occupancy: int | None
    flow_rate_per_minute: float
    average_observed_dwell_seconds: float
    maximum_observed_dwell_seconds: float
    peak_interval: PeakInterval | None
    peak_hour: PeakInterval | None


@dataclass
class _LineState:
    stable_side: int = 0
    stable_point: tuple[float, float] | None = None
    last_crossing_seconds: float | None = None


@dataclass
class _TrackState:
    first_seen_seconds: float
    last_seen_seconds: float
    lines: dict[str, _LineState] = field(default_factory=dict)


class TrafficCounter:
    """Aggregate events from temporary track trajectories.

    Counts are crossing events, not globally unique people. ``footfall_events``
    is defined as entry events for the configured entrance direction.
    """

    def __init__(
        self,
        source_id: str,
        counting: CountingConfig,
        aggregation: AggregationConfig,
    ) -> None:
        self.source_id = source_id
        self.config = counting
        self.aggregation = aggregation
        self.entry_count = 0
        self.exit_count = 0
        self.events: list[CrossingEvent] = []
        self._tracks: dict[int, _TrackState] = {}
        self._interval_counts: defaultdict[int, int] = defaultdict(int)
        self._hour_counts: defaultdict[int, int] = defaultdict(int)
        self._last_timestamp = 0.0
        self._first_timestamp: float | None = None
        self._current_visible = 0
        self._peak_visible = 0

    def update(
        self, tracks: list[TrackedPerson], timestamp_seconds: float
    ) -> TrafficSnapshot:
        if timestamp_seconds < self._last_timestamp:
            raise ValueError("Traffic timestamps must be monotonic")
        if self._first_timestamp is None:
            self._first_timestamp = timestamp_seconds
        self._last_timestamp = timestamp_seconds

        visible_by_roi = {
            roi.id: sum(
                point_in_polygon(track.bbox.footpoint, roi.points) for track in tracks
            )
            for roi in self.config.rois
        }
        visible_people = (
            next(iter(visible_by_roi.values())) if visible_by_roi else len(tracks)
        )
        self._current_visible = visible_people
        self._peak_visible = max(self._peak_visible, visible_people)

        for track in tracks:
            state = self._tracks.get(track.track_id)
            if state is None:
                state = _TrackState(timestamp_seconds, timestamp_seconds)
                self._tracks[track.track_id] = state
            state.last_seen_seconds = timestamp_seconds
            for line in self.config.lines:
                self._update_line(state, track, line, timestamp_seconds)

        return TrafficSnapshot(
            timestamp_seconds=timestamp_seconds,
            entry_count=self.entry_count,
            exit_count=self.exit_count,
            visible_by_roi=visible_by_roi,
            visible_people=visible_people,
            estimated_occupancy=self._estimated_occupancy(),
            footfall_events=self.entry_count,
            crossing_events=self.entry_count + self.exit_count,
        )

    def _update_line(
        self,
        state: _TrackState,
        track: TrackedPerson,
        line: CountingLineConfig,
        timestamp_seconds: float,
    ) -> None:
        line_state = state.lines.setdefault(line.id, _LineState())
        point = track.bbox.footpoint
        side = classify_line_side(
            point,
            line.start,
            line.end,
            self.config.line_hysteresis_pixels,
        )
        if side == 0:
            return
        if line_state.stable_side == 0:
            line_state.stable_side = side
            line_state.stable_point = point
            return
        if side == line_state.stable_side:
            line_state.stable_point = point
            return

        crossed_segment = (
            line_state.stable_point is not None
            and segments_intersect(line_state.stable_point, point, line.start, line.end)
        )
        cooldown_ok = (
            line_state.last_crossing_seconds is None
            or timestamp_seconds - line_state.last_crossing_seconds
            >= self.config.crossing_cooldown_seconds
        )
        previous_side = line_state.stable_side
        line_state.stable_side = side
        line_state.stable_point = point
        if not crossed_segment or not cooldown_ok:
            return

        is_negative_to_positive = previous_side < 0 and side > 0
        entry = (
            is_negative_to_positive
            if line.entry_direction == "negative_to_positive"
            else not is_negative_to_positive
        )
        direction: Direction = "entry" if entry else "exit"
        if entry:
            self.entry_count += 1
        else:
            self.exit_count += 1
        line_state.last_crossing_seconds = timestamp_seconds
        event = CrossingEvent(
            source_id=self.source_id,
            line_id=line.id,
            track_id=track.track_id,
            direction=direction,
            timestamp_seconds=timestamp_seconds,
        )
        self.events.append(event)
        interval_seconds = self.aggregation.interval_minutes * 60
        bucket = int(timestamp_seconds // interval_seconds) * interval_seconds
        self._interval_counts[bucket] += 1
        hour_bucket = int(timestamp_seconds // 3600) * 3600
        self._hour_counts[hour_bucket] += 1

    def summary(self) -> TrafficSummary:
        dwell_times = [
            track.last_seen_seconds - track.first_seen_seconds
            for track in self._tracks.values()
        ]
        duration = max(
            0.0,
            self._last_timestamp
            - (self._first_timestamp if self._first_timestamp is not None else 0.0),
        )
        total_crossings = self.entry_count + self.exit_count
        peak_interval = None
        if self._interval_counts:
            start, count = min(
                self._interval_counts.items(), key=lambda item: (-item[1], item[0])
            )
            peak_interval = PeakInterval(
                start_seconds=float(start),
                end_seconds=float(start + self.aggregation.interval_minutes * 60),
                crossing_events=count,
            )
        peak_hour = None
        if self._hour_counts:
            hour_start, hour_count = min(
                self._hour_counts.items(), key=lambda item: (-item[1], item[0])
            )
            peak_hour = PeakInterval(
                start_seconds=float(hour_start),
                end_seconds=float(hour_start + 3600),
                crossing_events=hour_count,
            )
        return TrafficSummary(
            entry_count=self.entry_count,
            exit_count=self.exit_count,
            footfall_events=self.entry_count,
            crossing_events=total_crossings,
            observed_track_ids=len(self._tracks),
            current_visible_people=self._current_visible,
            peak_visible_people=self._peak_visible,
            estimated_occupancy=self._estimated_occupancy(),
            flow_rate_per_minute=(total_crossings / duration * 60.0 if duration else 0.0),
            average_observed_dwell_seconds=(
                sum(dwell_times) / len(dwell_times) if dwell_times else 0.0
            ),
            maximum_observed_dwell_seconds=max(dwell_times, default=0.0),
            peak_interval=peak_interval,
            peak_hour=peak_hour,
        )

    def _estimated_occupancy(self) -> int | None:
        initial = self.aggregation.initial_occupancy
        if initial is None:
            return None
        return initial + self.entry_count - self.exit_count

