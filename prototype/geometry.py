"""Planar predicates for an orthogonal synthetic fixture. Distances are in mm."""

from math import hypot


def threshold_status(value, minimum, numeric_margin):
    if value - numeric_margin >= minimum:
        return "Pass"
    if value + numeric_margin < minimum:
        return "Fail"
    return "Unable to verify"


def intersects(a, b):
    return a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]


def corridor_width(bounds, obstacles):
    x0, y0, x1, y1 = bounds
    inside = [box for box in obstacles if box[0] < x1 and box[2] > x0
              and box[1] < y1 and box[3] > y0]
    stations = {x0, x1}
    for left, _, right, _ in inside:
        stations.add(max(x0, left))
        stations.add(min(x1, right))
    stations = sorted(stations)
    minimum = y1 - y0
    midpoints = [(left + right) / 2.0 for left, right in zip(stations, stations[1:])]
    for x in stations + midpoints:
        occupied = sorted((max(y0, lo), min(y1, hi)) for a, lo, b, hi in inside
                          if a <= x <= b)
        cursor = y0
        width = 0
        for lo, hi in occupied:
            width = max(width, lo - cursor)
            cursor = max(cursor, hi)
        minimum = min(minimum, max(width, y1 - cursor))
    return minimum


def turning_diameter(center, bounds, obstacles):
    x, y = center
    x0, y0, x1, y1 = bounds
    radius = min(x - x0, x1 - x, y - y0, y1 - y)
    for left, bottom, right, top in obstacles:
        radius = min(radius, hypot(max(left - x, x - right, 0),
                                   max(bottom - y, y - top, 0)))
    return 2 * max(0, radius)


def path_witness(points, width, obstacles):
    half = width / 2.0
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        if ax != bx and ay != by:
            raise ValueError("Route segments must be orthogonal")
        sweep = (min(ax, bx) - half, min(ay, by) - half,
                 max(ax, bx) + half, max(ay, by) + half)
        if any(intersects(sweep, obstacle) for obstacle in obstacles):
            return False
    return True
