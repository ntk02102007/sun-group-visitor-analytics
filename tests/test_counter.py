from visitor_analytics.config import (
    AggregationConfig,
    CountingConfig,
    CountingLineConfig,
    RoiConfig,
)
from visitor_analytics.counter import TrafficCounter
from visitor_analytics.schemas import BoundingBox, TrackedPerson


def _configuration(cooldown: float = 2.0) -> CountingConfig:
    return CountingConfig(
        lines=(
            CountingLineConfig(
                id="door",
                start=(0, 50),
                end=(100, 50),
                entry_direction="negative_to_positive",
            ),
        ),
        rois=(
            RoiConfig(
                id="inside",
                points=((0, 50), (100, 50), (100, 100), (0, 100)),
            ),
        ),
        crossing_cooldown_seconds=cooldown,
        line_hysteresis_pixels=3.0,
    )


def _track(y2: float, track_id: int = 1, x_center: float = 50) -> TrackedPerson:
    return TrackedPerson(
        bbox=BoundingBox(x_center - 5, y2 - 20, x_center + 5, y2),
        track_id=track_id,
        confidence=0.9,
    )


def test_bidirectional_crossing_and_legitimate_reentry() -> None:
    counter = TrafficCounter("camera", _configuration(), AggregationConfig(1, 4))

    counter.update([_track(40)], 0.0)
    entry = counter.update([_track(60)], 3.0)
    exit_snapshot = counter.update([_track(40)], 6.0)

    assert entry.entry_count == 1
    assert exit_snapshot.exit_count == 1
    assert [event.direction for event in counter.events] == ["entry", "exit"]
    assert exit_snapshot.estimated_occupancy == 4
    assert exit_snapshot.footfall_events == 1
    assert exit_snapshot.crossing_events == 2


def test_jitter_band_and_cooldown_prevent_duplicates() -> None:
    counter = TrafficCounter("camera", _configuration(cooldown=5.0), AggregationConfig())

    counter.update([_track(40)], 0.0)
    counter.update([_track(49)], 0.5)
    counter.update([_track(52)], 1.0)
    counter.update([_track(60)], 2.0)
    counter.update([_track(40)], 3.0)  # reverse movement is inside cooldown
    counter.update([_track(60)], 4.0)  # another jitter crossing is also suppressed

    assert counter.entry_count == 1
    assert counter.exit_count == 0
    assert len(counter.events) == 1


def test_crossing_outside_finite_line_is_not_counted() -> None:
    counter = TrafficCounter("camera", _configuration(), AggregationConfig())
    counter.update([_track(40, x_center=150)], 0.0)
    counter.update([_track(60, x_center=150)], 3.0)

    assert not counter.events


def test_roi_visible_peak_dwell_flow_and_peak_interval() -> None:
    counter = TrafficCounter("camera", _configuration(), AggregationConfig(1))
    first = counter.update([_track(40), _track(70, track_id=2)], 0.0)
    second = counter.update([_track(60), _track(80, track_id=2)], 10.0)
    summary = counter.summary()

    assert first.visible_people == 1
    assert second.visible_people == 2
    assert summary.peak_visible_people == 2
    assert summary.observed_track_ids == 2
    assert summary.average_observed_dwell_seconds == 10.0
    assert summary.maximum_observed_dwell_seconds == 10.0
    assert summary.flow_rate_per_minute == 6.0
    assert summary.peak_interval is not None
    assert summary.peak_interval.crossing_events == 1
    assert summary.peak_hour is not None
    assert summary.peak_hour.crossing_events == 1
    assert summary.estimated_occupancy is None


def test_timestamps_must_be_monotonic() -> None:
    counter = TrafficCounter("camera", _configuration(), AggregationConfig())
    counter.update([], 3.0)

    try:
        counter.update([], 2.0)
    except ValueError as exc:
        assert "monotonic" in str(exc)
    else:
        raise AssertionError("Expected non-monotonic timestamps to be rejected")

