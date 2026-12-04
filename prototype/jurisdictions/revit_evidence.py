"""Extract confirmed modeled widths and straight ramp flights from native Revit."""
from itertools import product


def physical_solids(geometry):
    for item in geometry or ():
        if isinstance(item, DB.GeometryInstance):
            yield from physical_solids(item.GetInstanceGeometry())
        elif isinstance(item, DB.Solid) and item.Volume > 1e-9:
            yield item


def bounding_corners(element, transform):
    box = element.get_BoundingBox(None)
    return ([transform.OfPoint(box.Transform.OfPoint(DB.XYZ(*xyz))) for xyz in
             product((box.Min.X, box.Max.X), (box.Min.Y, box.Max.Y), (box.Min.Z, box.Max.Z))]
            if box else [])


def numeric_bounds(points):
    return [[min(getattr(p, a) for p in points) for a in "XYZ"],
            [max(getattr(p, a) for p in points) for a in "XYZ"]] if points else None


def door_width_from_model(door, context, transform):
    if context.get("verified_open_pose") != "manual_90":
        raise ValueError("Confirm that this manual swinging leaf is physically modeled at 90 degrees.")
    ids = context.get("clear_width_component_uids")
    if not isinstance(ids, list) or len(ids) != 2 or ids[0] == ids[1]:
        raise ValueError("Identify two distinct nested components for the limiting leaf-side geometry and opposing stop.")
    children = set(door.GetSubComponentIds())
    axis = transform.OfVector(door.HandOrientation).Normalize()
    intervals = []
    face_axis = transform.OfVector(door.FacingOrientation).Normalize()
    depths = []
    for uid in ids:
        element = door.Document.GetElement(uid)
        if element is None or element.Id not in children:
            raise ValueError("The limiting solid must be a shared nested component of the audited door.")
        edges = [edge for solid in physical_solids(element.get_Geometry(DB.Options())) for edge in solid.Edges]
        vertices = [transform.OfPoint(point) for edge in edges for point in edge.Tessellate()]
        if not vertices:
            raise ValueError("Limiting door component lacks solid geometry.")
        if any(not isinstance(edge.AsCurve(), DB.Line) for edge in edges):
            raise ValueError("A curved limiting component requires direct review.")
        lines = [point.DotProduct(axis) for point in vertices]
        intervals.append((min(lines), max(lines)))
        depth = [point.DotProduct(face_axis) for point in vertices]
        depths.append((min(depth), max(depth)))
    if max(item[0] for item in depths) >= min(item[1] for item in depths):
        raise ValueError("The limiting solids do not overlap in depth. Check the selected evidence and door pose.")
    left, right = sorted(intervals)
    measured = max(0, mm(right[0] - left[1]))
    witness = []
    if measured > 0 and abs(axis.DotProduct(face_axis)) < 1e-7:
        station = (max(item[0] for item in depths) + min(item[1] for item in depths)) / 2
        for x in (left[1], right[0]):
            point = axis.Multiply(x).Add(face_axis.Multiply(station))
            witness.append([point.X, point.Y])
    return {"width_mm": measured, "door_witness_internal_xy": witness}


def straight_ramp_flights(element, transform):
    """Rectangular walking faces with level end edges and uniform slope."""
    flights = []
    solids = list(physical_solids(element.get_Geometry(DB.Options())))
    if len(solids) != 1:
        raise ValueError("Expected a single connected native ramp solid.")
    tol = DB.UnitUtils.ConvertToInternalUnits(0.1, DB.UnitTypeId.Millimeters)
    for face in solids[0].Faces:
        if not isinstance(face, DB.PlanarFace):
            if any(transform.OfVector(face.ComputeNormal(uv)).Z > 0.001 for uv in
                   (face.GetBoundingBox().Min, face.GetBoundingBox().Max)):
                raise ValueError("Curved ramp walking faces need direct review.")
            continue
        normal = transform.OfVector(face.FaceNormal)
        if normal.Z <= 0.000001 or normal.Z >= 0.999999999:
            continue
        loops = list(face.GetEdgesAsCurveLoops())
        edges = list(loops[0]) if len(loops) == 1 else []
        if len(edges) != 4 or any(not isinstance(edge, DB.Line) for edge in edges):
            raise ValueError("A split or irregular ramp face needs direct review.")
        if any(abs(edges[i].Direction.DotProduct(edges[(i + 1) % 4].Direction)) > 1e-7 for i in range(4)):
            raise ValueError("The ramp face needs rectangular geometry with an unambiguous travel axis.")
        points = sorted((transform.OfPoint(edge.GetEndPoint(0)) for edge in edges), key=lambda p: p.Z)
        lo, hi = points[0].Add(points[1]).Multiply(0.5), points[2].Add(points[3]).Multiply(0.5)
        rise, going = hi.Z - lo.Z, math.hypot(hi.X - lo.X, hi.Y - lo.Y)
        if points[1].Z - points[0].Z > tol or points[3].Z - points[2].Z > tol or going <= tol or rise <= tol:
            raise ValueError("Ramp direction or cross slope makes the running slope ambiguous.")
        flights.append({"rise_mm": mm(rise), "run_mm": mm(going), "bounds_internal": numeric_bounds(points),
                        "witness_internal": [[p.X, p.Y, p.Z] for p in (lo, hi)]})
    if not flights:
        raise ValueError("No sloping rectangular walking face was found.")
    return sorted(flights, key=lambda f: f["bounds_internal"])


def context_manifest(doc):
    path = Path(doc.PathName).with_suffix(".accessibility.json")
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if data.get("schema_version") != 1 or not isinstance(data.get("components"), dict):
        raise ValueError("Invalid project accessibility evidence manifest.")
    if any(not isinstance(context, dict) or
           not isinstance(context.get("flights", {}), dict) or
           any(not isinstance(flight, dict) for flight in context.get("flights", {}).values())
           for context in data["components"].values()):
        raise ValueError("Project evidence entries and their optional flight overrides must be JSON objects.")
    return data["components"]


def native_component_evidence(doc, manifest):
    categories = (("door", DB.BuiltInCategory.OST_Doors), ("ramp", DB.BuiltInCategory.OST_Ramps))
    rows = []

    def collect(current, transform, path, ancestors):
        for kind, category in categories:
            elements = DB.FilteredElementCollector(current).OfCategory(category).WhereElementIsNotElementType()
            for element in elements:
                key = "/".join(path + [element.UniqueId])
                if (kind == "door" and isinstance(element, DB.FamilyInstance) and
                        element.SuperComponent is not None and key not in manifest):
                    continue
                context = manifest.get(key, {})
                if not isinstance(context, dict):
                    raise ValueError("Invalid context for " + key)
                if element.LevelId != DB.ElementId.InvalidElementId:
                    level = current.GetElement(element.LevelId)
                else:
                    level = None
                bounds = numeric_bounds(bounding_corners(element, transform))
                plan_elevation = transform.OfPoint(DB.XYZ(0, 0, level.ProjectElevation)).Z if level else None
                base = {"kind": kind, "key": key, "element_ids": [str(element.Id)], "unique_ids": [element.UniqueId],
                        "location": "{} / {} / {}".format(current.Title, level.Name if level else "Level unconfirmed", element.Name),
                        "source_model": current.PathName, "link_instance_path": path,
                        "bounds_internal": bounds, "context": context, "plan_elevation_internal": plan_elevation}
                # Every candidate stays visible when its evidence is missing.
                try:
                    if kind == "door":
                        if not isinstance(element, DB.FamilyInstance):
                            raise ValueError("Imported or non-family door needs verified opening geometry.")
                        base["nested_components"] = [
                            {"id": str(child.Id), "unique_id": child.UniqueId, "name": child.Name}
                            for sub_id in element.GetSubComponentIds() if (child := current.GetElement(sub_id))]
                        details = [door_width_from_model(element, context, transform)]
                    else:
                        details = straight_ramp_flights(element, transform)
                except Exception as error:
                    details = [{"evidence_issue": str(error)}]
                for number, detail in enumerate(details, 1):
                    row = {**base, **detail}
                    if kind == "ramp" and "rise_mm" in detail:
                        row["location"] += " / flight " + str(number)
                        row["flight"] = number
                        flight_contexts = context.get("flights", {})
                        row["context"] = {**context, **flight_contexts.get(str(number), {})}
                    rows.append(row)
        for link in DB.FilteredElementCollector(current).OfClass(DB.RevitLinkInstance):
            linked = link.GetLinkDocument()
            key_path = path + [link.UniqueId]
            if linked is None or any(linked.Equals(parent) for parent in ancestors):
                # A missing linked document may hide either kind of candidate.
                for kind, _ in categories:
                    rows.append({"kind": kind, "key": "/".join(key_path), "location": link.Name, "element_ids": [str(link.Id)],
                                 "unique_ids": [link.UniqueId], "link_instance_path": key_path,
                                 "candidate_inventory_issue": True,
                                 "evidence_issue": "Load or resolve the relevant link before assessing its contents."})
            else:
                collect(linked, transform.Multiply(link.GetTransform()), key_path, ancestors + [linked])

    collect(doc, DB.Transform.Identity, [], [doc])
    return rows


def fixture_component_evidence(doc):
    """Controlled mock-up with independent face witnesses. No fixture assumptions enter the native adapter."""
    objects = tagged_objects(doc)
    if not objects:
        return None
    raw = entrance_report(doc, DEFAULTS)
    results = {row["check"]: row["measured"] for row in raw["findings"]}
    door_width = results.get("main_door_clear_width_mm")
    leaf, stop = raw["evidence"].get("open_leaf"), raw["evidence"].get("stop")
    witness = []
    if door_width and leaf and stop:
        station = (max(axis_range(leaf, 0)[0], axis_range(stop, 0)[0]) +
                   min(axis_range(leaf, 0)[1], axis_range(stop, 0)[1])) / 2
        scale = DB.UnitUtils.ConvertToInternalUnits(1, DB.UnitTypeId.Millimeters)
        witness = [[station * scale, edge * scale] for edge in (axis_range(leaf, 1)[1], axis_range(stop, 1)[0])]
    deck = raw["evidence"].get("ramp")
    plan_z = (DB.UnitUtils.ConvertToInternalUnits(axis_range(deck, 2)[0], DB.UnitTypeId.Millimeters)
              if deck else None)
    depth = 150  # Fixture declares a shallow opening for this comparison scenario.
    common = {"required_access_scope": True}
    specs = [
        ("door", ("open_leaf", "stop"), {"width_mm": door_width, "door_witness_internal_xy": witness},
         {"opening_role": "main", "approach": "external_public", "ordinary_projections": True,
          "opening_depth_mm": depth, "building_condition": "new"}),
        ("ramp", ("ramp",), {"rise_mm": raw["ramp_rise_mm"], "run_mm": raw["ramp_run_mm"]},
         {"rise_basis_confirmed": True, "table_1": True, "existing_space_constraint": False})
    ]
    return [{"kind": kind, "key": "fixture/" + kind, "location": "Controlled entrance assembly",
             "element_ids": [str(objects[role].Id) for role in roles if role in objects],
             "unique_ids": [objects[role].UniqueId for role in roles if role in objects],
             "bounds_internal": numeric_bounds([p for role in roles if role in objects
                                               for p in bounding_corners(objects[role], DB.Transform.Identity)]),
             "source_model": doc.PathName, "link_instance_path": [], "plan_elevation_internal": plan_z,
             "context": {**common, **context}, **measured}
            for kind, roles, measured, context in specs]
