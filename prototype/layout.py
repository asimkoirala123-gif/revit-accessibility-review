"""Source dimensions for the deliberately rectilinear Revit demonstration."""

MARK = "UD-DEMO:"
REVISION = "Kathmandu Health Post / prototype 1"
WALL_MM = 150
WALL_HEIGHT_MM = 3000
DOOR_HEIGHT_MM = 2100
NUMERIC_MARGIN_MM = 0.01
ENTRY_Y = 5000
CORRIDOR_X = (500, 11800)
TURN_CENTER = (10600, 1900)
ROUTE_SQUARE_MM = 800

# name, wall side, portal centre, design clear width, tentative screening minimum
PORTALS = [
    ("Main entry", "west", ENTRY_Y, 1000, 900),
    ("Reception", "north", 1900, 920, 800),
    ("Consultation 1", "north", 5800, 820, 800),
    ("Consultation 2", "north", 9800, 770, 800),
    ("Treatment", "south", 1900, 960, 800),
    ("Staff / store", "south", 5800, 850, 800),
    ("Accessible WC", "south", 9800, 830, 800),
]

SIDE_COORD = {"west": 75, "north": 6075, "south": 3925}
LABELS = [
    ("Reception / waiting", 2100, 8050), ("Consultation 1", 6100, 8050),
    ("Consultation 2", 10050, 8050), ("Treatment", 2100, 1950),
    ("Staff / store", 6100, 1950), ("Accessible WC", 10150, 1950),
    ("Corridor", 5950, 5000),
]


def portal_edges(center, width):
    near = center - width / 2.0
    far = center + width / 2.0
    return near - 80, near, far, far + 35


def fixture_walls():
    walls = {
        "outside-east": (11925, 0, 11925, 10000),
        "outside-north": (0, 9925, 12000, 9925),
        "outside-south": (0, 75, 12000, 75),
        "north-1": (4000, 6075, 4000, 9925),
        "north-2": (8000, 6075, 8000, 9925),
        "south-1": (4000, 75, 4000, 3925),
        "south-2": (8000, 75, 8000, 3925),
    }
    for side, axis in SIDE_COORD.items():
        start, end = (75, 9925) if side == "west" else (75, 11925)
        gaps = sorted(portal_edges(center, width) for _, row, center, width, _ in PORTALS
                      if row == side)
        for index, (lo, hi) in enumerate(
            zip([start] + [g[3] for g in gaps], [g[0] for g in gaps] + [end])
        ):
            walls["{}-segment-{}".format(side, index)] = (
                (axis, lo, axis, hi) if side == "west" else (lo, axis, hi, axis)
            )
    return walls


def fixture_solids():
    solids = {}
    for name, side, center, width, _ in PORTALS:
        low, near, far, high = portal_edges(center, width)
        cross = SIDE_COORD[side]
        lower, upper = cross - 75, cross + 75
        if side == "west":
            near_stop = (lower, low, upper, near - 45)
            far_stop = (lower, far, upper, high)
            leaf = (upper, near - 45, upper + 850, near)
        else:
            near_stop = (low, lower, near - 45, upper)
            far_stop = (far, lower, high, upper)
            a, b = (upper, upper + 850) if side == "north" else (lower - 850, lower)
            leaf = (near - 45, a, near, b)
        solids[name + "/near jamb"] = (near_stop, DOOR_HEIGHT_MM)
        solids[name + "/opposite stop"] = (far_stop, DOOR_HEIGHT_MM)
        solids[name + "/open leaf"] = (leaf, DOOR_HEIGHT_MM)
    solids["corridor cabinet"] = ((7600, 4000, 8300, 4300), 1100)
    solids["WC fixture envelope"] = ((11200, 200, 11850, 950), 850)
    return solids
