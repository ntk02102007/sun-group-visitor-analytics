import pytest

from visitor_analytics.geometry import (
    classify_line_side,
    point_in_polygon,
    segments_intersect,
    signed_distance_to_line,
)


def test_signed_distance_and_hysteresis() -> None:
    assert signed_distance_to_line((5, 3), (0, 0), (10, 0)) == pytest.approx(3)
    assert classify_line_side((5, 3), (0, 0), (10, 0), 2) == 1
    assert classify_line_side((5, -3), (0, 0), (10, 0), 2) == -1
    assert classify_line_side((5, 1), (0, 0), (10, 0), 2) == 0


@pytest.mark.parametrize(
    ("point", "expected"),
    [((5, 5), True), ((0, 5), True), ((10, 10), True), ((11, 5), False)],
)
def test_roi_inclusion_includes_boundary(
    point: tuple[float, float], expected: bool
) -> None:
    assert point_in_polygon(point, ((0, 0), (10, 0), (10, 10), (0, 10))) is expected


def test_finite_segments_must_overlap() -> None:
    assert segments_intersect((5, -5), (5, 5), (0, 0), (10, 0)) is True
    assert segments_intersect((15, -5), (15, 5), (0, 0), (10, 0)) is False


def test_zero_length_line_is_rejected() -> None:
    with pytest.raises(ValueError, match="must differ"):
        signed_distance_to_line((1, 1), (0, 0), (0, 0))

