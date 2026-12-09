"""Pure geometry helpers for source-coordinate counting."""

from __future__ import annotations

import math
from typing import Sequence

Point = tuple[float, float]


def signed_distance_to_line(point: Point, start: Point, end: Point) -> float:
    """Signed perpendicular distance to the infinite directed line in pixels."""

    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length = math.hypot(dx, dy)
    if length == 0:
        raise ValueError("Line start and end must differ")
    return (dx * (point[1] - start[1]) - dy * (point[0] - start[0])) / length


def classify_line_side(
    point: Point, start: Point, end: Point, hysteresis_pixels: float
) -> int:
    distance = signed_distance_to_line(point, start, end)
    if abs(distance) <= hysteresis_pixels:
        return 0
    return 1 if distance > 0 else -1


def point_in_polygon(point: Point, polygon: Sequence[Point]) -> bool:
    """Return true inside or on the boundary of a simple polygon."""

    if len(polygon) < 3:
        raise ValueError("A polygon requires at least three points")
    inside = False
    x, y = point
    previous = polygon[-1]
    for current in polygon:
        if _point_on_segment(point, previous, current):
            return True
        x1, y1 = previous
        x2, y2 = current
        if (y1 > y) != (y2 > y):
            intersection_x = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < intersection_x:
                inside = not inside
        previous = current
    return inside


def segments_intersect(a1: Point, a2: Point, b1: Point, b2: Point) -> bool:
    """Return true when two finite, inclusive line segments intersect."""

    orientations = (
        _orientation(a1, a2, b1),
        _orientation(a1, a2, b2),
        _orientation(b1, b2, a1),
        _orientation(b1, b2, a2),
    )
    o1, o2, o3, o4 = orientations
    if o1 * o2 < 0 and o3 * o4 < 0:
        return True
    return (
        (o1 == 0 and _point_on_segment(b1, a1, a2))
        or (o2 == 0 and _point_on_segment(b2, a1, a2))
        or (o3 == 0 and _point_on_segment(a1, b1, b2))
        or (o4 == 0 and _point_on_segment(a2, b1, b2))
    )


def _orientation(a: Point, b: Point, c: Point) -> int:
    value = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if math.isclose(value, 0.0, abs_tol=1e-9):
        return 0
    return 1 if value > 0 else -1


def _point_on_segment(point: Point, start: Point, end: Point) -> bool:
    if _orientation(start, end, point) != 0:
        return False
    return (
        min(start[0], end[0]) - 1e-9 <= point[0] <= max(start[0], end[0]) + 1e-9
        and min(start[1], end[1]) - 1e-9
        <= point[1]
        <= max(start[1], end[1]) + 1e-9
    )

