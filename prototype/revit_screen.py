"""Read Revit geometry from the synthetic fixture and report the four checks."""

import clr
clr.AddReference("RevitAPI")
from Autodesk.Revit import DB


def millimeter_unit():
    if hasattr(DB, "UnitTypeId"):
        return DB.UnitTypeId.Millimeters
    return DB.DisplayUnitType.DUT_MILLIMETERS


def from_internal(value):
    return DB.UnitUtils.ConvertFromInternalUnits(value, millimeter_unit())


def to_internal(value):
    return DB.UnitUtils.ConvertToInternalUnits(value, millimeter_unit())


def measured_box(element):
    bounds = element.get_BoundingBox(None)
    if bounds is None:
        raise ValueError("Bounding box unavailable for element {}".format(element.Id))
    return tuple(from_internal(value) for value in (
        bounds.Min.X, bounds.Min.Y, bounds.Max.X, bounds.Max.Y
    ))


def wall_box(line):
    x0, y0, x1, y1 = line
    half = WALL_MM / 2.0
    if x0 == x1:
        return x0 - half, y0, x1 + half, y1
    return x0, y0 - half, x1, y1 + half


def collect_fixture(doc):
    walls = {}
    solids = {}
    for element in DB.FilteredElementCollector(doc).OfClass(DB.Wall):
        parameter = element.get_Parameter(DB.BuiltInParameter.ALL_MODEL_MARK)
        mark = parameter.AsString() if parameter else None
        if not mark or not mark.startswith(MARK) or mark[len(MARK):] in walls:
            raise ValueError("Unknown or duplicated wall. Open the packaged fixture.")
        walls[mark[len(MARK):]] = element

    for element in DB.FilteredElementCollector(doc).OfClass(DB.DirectShape):
        mark = element.ApplicationDataId
        if not mark or not mark.startswith(MARK) or mark[len(MARK):] in solids:
            raise ValueError("Unknown or duplicated model solid. Open the packaged fixture.")
        solids[mark[len(MARK):]] = element

    floors = list(DB.FilteredElementCollector(doc).OfClass(DB.Floor))
    if len(floors) != 1:
        raise ValueError("Expected the single level fixture slab.")
    slab = floors[0]
    slab_mark = slab.get_Parameter(DB.BuiltInParameter.ALL_MODEL_MARK)
    expected_slab = (0, 0, 12000, 10000)
    if (not slab_mark or slab_mark.AsString() != MARK + "slab"
        or any(abs(a - b) > NUMERIC_MARGIN_MM for a, b in zip(measured_box(slab), expected_slab))
        or abs(from_internal(slab.get_BoundingBox(None).Max.Z)) > NUMERIC_MARGIN_MM):
        raise ValueError("The fixture slab has changed.")

    slab_sketch = doc.GetElement(slab.SketchId)
    loops = list(slab_sketch.Profile) if slab_sketch else []
    edges = list(loops[0]) if len(loops) == 1 else []
    corners = {(0.0, 0.0), (12000.0, 0.0), (12000.0, 10000.0), (0.0, 10000.0)}
    if len(edges) != 4 or any(not isinstance(edge, DB.Line) for edge in edges):
        raise ValueError("The fixture slab profile has changed.")
    points = {tuple(round(from_internal(component), 2) for component in (point.X, point.Y))
              for edge in edges for point in (edge.GetEndPoint(0), edge.GetEndPoint(1))}
    if points != corners:
        raise ValueError("The fixture slab profile has changed.")

    known = {element.Id for element in list(walls.values()) + list(solids.values()) + [slab]}
    known.add(slab.SketchId)
    known.update(slab_sketch.GetAllElements())
    scale = 1 / from_internal(1.0)
    outline = DB.Outline(DB.XYZ(-1000 * scale, 0, 0),
                         DB.XYZ(12000 * scale, 10000 * scale, WALL_HEIGHT_MM * scale))
    nearby = (DB.FilteredElementCollector(doc).WhereElementIsNotElementType()
              .WhereElementIsViewIndependent().WherePasses(DB.BoundingBoxIntersectsFilter(outline)))
    # Cameras and section boxes created by review views cannot obstruct a route.
    view_metadata = set()
    for name in ("OST_Cameras", "OST_SectionBox"):
        builtin_category = getattr(DB.BuiltInCategory, name, None)
        if builtin_category is not None:
            view_metadata.add(DB.ElementId(builtin_category))
    sketch_category = DB.ElementId(DB.BuiltInCategory.OST_SketchLines)
    for element in nearby:
        category = element.Category
        if (element.Id not in known and category and category.CategoryType == DB.CategoryType.Model
            and category.Id not in view_metadata
            and not (category.Id == sketch_category and isinstance(element, DB.ModelLine))
            and not isinstance(element, (DB.Level, DB.Grid, DB.ReferencePlane, DB.SpatialElement,
                                      DB.BasePoint, DB.InternalOrigin))):
            raise ValueError("Unrecognized model element in screening extents: {} ({} / {})".format(
                element.Id, category.Name, element.GetType().Name))

    if (DB.FilteredElementCollector(doc).OfClass(DB.RevitLinkInstance).GetElementCount()
        or DB.FilteredElementCollector(doc).OfClass(DB.ImportInstance).GetElementCount()):
        raise ValueError("Links and imports are outside the fixture domain.")

    wall_specs = fixture_walls()
    solid_specs = fixture_solids()
    if set(walls) != set(wall_specs) or set(solids) != set(solid_specs):
        raise ValueError("Missing fixture components. Open the packaged fixture.")

    wall_bounds = {name: measured_box(element) for name, element in walls.items()}
    solid_bounds = {name: measured_box(element) for name, element in solids.items()}
    for name, line in wall_specs.items():
        if any(abs(actual - expected) > NUMERIC_MARGIN_MM
               for actual, expected in zip(wall_bounds[name], wall_box(line))):
            raise ValueError("A fixture wall has changed: " + name)
    for name, (expected, height) in solid_specs.items():
        if any(abs(actual - target) > NUMERIC_MARGIN_MM
               for actual, target in zip(solid_bounds[name], expected)):
            raise ValueError("A fixture solid has changed: " + name)
        bounds = solids[name].get_BoundingBox(None)
        if (abs(from_internal(bounds.Min.Z)) > NUMERIC_MARGIN_MM
            or abs(from_internal(bounds.Max.Z) - height) > NUMERIC_MARGIN_MM):
            raise ValueError("Fixture component height or elevation has changed: " + name)
    return walls, solids, wall_bounds, solid_bounds


def finding(check, name, status, value, limit, evidence, note):
    return {"check": check, "location": name, "result": status,
            "measured_mm": value, "screening_minimum_mm": limit,
            "evidence_element_unique_ids": evidence, "note": note}


def screen_fixture(doc):
    result = {"fixture": None, "profile": "Synthetic research comparators",
              "revit": doc.Application.VersionBuild,
              "coordinate_frame": "Revit internal origin and axes, mm",
              "numeric_margin_mm": NUMERIC_MARGIN_MM,
              "disclaimer": "Synthetic research screening only. Legal applicability unresolved.",
              "findings": []}
    rows = result["findings"]
    try:
        walls, solids, wall_bounds, solid_bounds = collect_fixture(doc)
    except ValueError as error:
        rows.append(finding("fixture", doc.Title, "Unable to verify", None, None, [],
                            str(error)))
        return result

    result["fixture"] = REVISION
    for name, side, _, _, limit in PORTALS:
        near = name + "/open leaf"
        far = name + "/opposite stop"
        axis = 1 if side == "west" else 0
        clearance = solid_bounds[far][axis] - solid_bounds[near][axis + 2]
        rows.append(finding("door clear width", name,
                            threshold_status(clearance, limit, NUMERIC_MARGIN_MM),
                            clearance, limit, [solids[near].UniqueId, solids[far].UniqueId],
                            "Clear gap between modelled 90-degree leaf and opposite stop. NBC 5.2 B/C."))
    y0 = wall_bounds["south-segment-0"][3]
    y1 = wall_bounds["north-segment-0"][1]
    corridor = (CORRIDOR_X[0], y0, CORRIDOR_X[1], y1)
    obstructions = list(wall_bounds.values()) + list(solid_bounds.values())
    width = corridor_width(corridor, obstructions)
    cabinet_width = corridor_width(corridor, [solid_bounds["corridor cabinet"]])
    rows.append(finding("corridor clear width", "Main corridor",
                        threshold_status(width, 1800, NUMERIC_MARGIN_MM), width, 1800,
                        [walls["south-segment-0"].UniqueId, walls["north-segment-0"].UniqueId,
                         solids["Main entry/open leaf"].UniqueId, solids["corridor cabinet"].UniqueId],
                        "Minimum perpendicular clear span. Cabinet section: {:.0f} mm. NBC Table 3 comparison.".format(
                            cabinet_width)))

    wc_walls = ["south-2", "outside-south", "outside-east", "south-segment-3"]
    wc = (wall_bounds[wc_walls[0]][2], wall_bounds[wc_walls[1]][3],
          wall_bounds[wc_walls[2]][0], wall_bounds[wc_walls[3]][1])
    wc_obstacles = ["WC fixture envelope", "Accessible WC/open leaf"]
    diameter = turning_diameter(TURN_CENTER, wc, [solid_bounds[name] for name in wc_obstacles])
    turning = threshold_status(diameter, 1500, NUMERIC_MARGIN_MM)
    if turning == "Fail":
        turning = "Unable to verify"
    rows.append(finding("turning circle witness", "Accessible WC", turning, diameter, 1500,
                        [walls[n].UniqueId for n in wc_walls] + [solids[n].UniqueId for n in wc_obstacles],
                        "Circle centred at {} mm. A failed witness leaves other centres unresolved.".format(
                            TURN_CENTER)))

    route_evidence = [walls[name].UniqueId for name in sorted(walls)]
    route_evidence += [solids[name].UniqueId for name in sorted(solids)]
    corridor_y = (y0 + y1) / 2.0
    entry_leaf = solid_bounds["Main entry/open leaf"]
    entry_stop = solid_bounds["Main entry/opposite stop"]
    entry_y = (entry_leaf[3] + entry_stop[1]) / 2.0
    for name, side, _, _, _ in PORTALS:
        if side == "west" or name == "Staff / store":
            continue
        near = name + "/open leaf"
        far = name + "/opposite stop"
        x = (solid_bounds[near][2] + solid_bounds[far][0]) / 2.0
        endpoint_y = 7800 if side == "north" else 2250
        points = [(-500, entry_y), (1200, entry_y), (1200, corridor_y),
                  (x, corridor_y), (x, endpoint_y)]
        connected = path_witness(points, ROUTE_SQUARE_MM + NUMERIC_MARGIN_MM, obstructions)
        row = finding("horizontal route witness", name,
                      "Pass" if connected else "Unable to verify", None, None,
                      route_evidence,
                      "Declared path tested with an {} mm square. A failed witness leaves alternatives unresolved.".format(
                          ROUTE_SQUARE_MM))
        row["path_mm"] = points
        rows.append(row)
    return result
