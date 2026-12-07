"""Bounded disk-clearance search for a flat rectangular floor and box obstacles."""

import math
from collections import deque


def inset(box, dx, dy):
    x0, y0, x1, y1 = box
    return x0 + dx, y0 + dy, x1 - dx, y1 - dy


def valid(box):
    return box[0] < box[2] and box[1] < box[3]


def contains(box, point):
    return box[0] <= point[0] <= box[2] and box[1] <= point[1] <= box[3]


def expanded_boxes(obstacles, rectangles):
    return [inset(box, -x, -y) for box in obstacles for x, y in rectangles]


def coordinate_axis(lo, hi, cuts):
    edges = sorted({lo, hi, *(value for value in cuts if lo < value < hi)})
    return sorted(edges + [(a + b) / 2 for a, b in zip(edges, edges[1:])])


def frontier(floor, obstacles, rectangles, points=(), tolerance=0):
    xmax = max(x for x, _ in rectangles)
    ymax = max(y for _, y in rectangles)
    bounds = inset(floor, xmax + tolerance, ymax + tolerance)
    if not valid(bounds):
        return None
    padded = (inset(box, -tolerance, -tolerance) for box in obstacles)
    blocked = expanded_boxes(filter(valid, padded), rectangles)
    xs = coordinate_axis(bounds[0], bounds[2], [p[0] for p in points] +
                         [x for box in blocked for x in (box[0], box[2])])
    ys = coordinate_axis(bounds[1], bounds[3], [p[1] for p in points] +
                         [y for box in blocked for y in (box[1], box[3])])
    free = {(i, j) for i, x in enumerate(xs) for j, y in enumerate(ys)
            if not any(contains(box, (x, y)) for box in blocked)}
    return xs, ys, free


def route_paths(region, start, destinations):
    if region is None:
        return {}
    xs, ys, free = region

    def grid_point(point):
        if point[0] not in xs or point[1] not in ys:
            return None
        return xs.index(point[0]), ys.index(point[1])

    root = grid_point(start)
    if root not in free:
        return {}
    previous = {root: None}
    queue = deque([root])
    while queue:
        i, j = queue.popleft()
        for nxt in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
            if nxt in free and nxt not in previous:
                previous[nxt] = (i, j)
                queue.append(nxt)

    paths = {}
    for name, point in destinations.items():
        node = grid_point(point)
        if node not in previous:
            continue
        path = []
        while node is not None:
            x, y = xs[node[0]], ys[node[1]]
            if len(path) >= 2 and (x == path[-1][0] == path[-2][0] or y == path[-1][1] == path[-2][1]):
                path.pop()
            path.append((x, y))
            node = previous[node]
        paths[name] = path[::-1]
    return paths


def disk_bounds(diameter, margin):
    radius = diameter / 2
    if not math.isfinite(radius) or not 0 < margin < radius:
        raise ValueError("Disk diameter and margin must be positive and finite.")
    inner = radius - margin
    # Each corner of each inner rectangle is on or inside the smaller disk.
    rectangles = [(inner * x, inner * math.sqrt(1 - x * x)) for x in (0.1, 0.5, 0.70710678, 0.86, 0.995)]
    return [(radius, radius)], rectangles


def check_routes(floor, obstacles, start, destinations, diameter, margin):
    outer, inner = disk_bounds(diameter, margin)
    points = [start, *destinations.values()]
    passed = route_paths(frontier(floor, obstacles, outer, points, margin), start, destinations)
    possible = route_paths(frontier(floor, obstacles, inner, points, -margin), start, destinations)
    return {name: {"result": "Pass" if name in passed else "Unable to verify" if name in possible else "Fail",
                   "path_mm": passed.get(name)} for name in destinations}


def check_turning(floor, obstacles, diameter, margin):
    outer, inner = disk_bounds(diameter, margin)
    definite = frontier(floor, obstacles, outer, tolerance=margin)
    if definite and definite[2]:
        xs, ys, free = definite
        i, j = min(free, key=lambda node: ((xs[node[0]] - (floor[0] + floor[2]) / 2) ** 2 +
                                           (ys[node[1]] - (floor[1] + floor[3]) / 2) ** 2, node))
        return {"result": "Pass", "center_mm": (xs[i], ys[j])}
    possible = frontier(floor, obstacles, inner, tolerance=-margin)
    return {"result": "Unable to verify" if possible and possible[2] else "Fail", "center_mm": None}
