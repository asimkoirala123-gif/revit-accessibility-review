"""Create the working pair from the publisher RVT. Execute through Revit."""
import os

def prepare(application, directory):
    src = os.path.join(directory, "Autodesk_Basic_Source.rvt")
    paths = [os.path.join(directory, name) for name in
             ("Passage_Baseline.rvt", "Passage_Obstructed.rvt")]
    if any(os.path.exists(path) for path in paths):
        raise ValueError("The working pair already exists; preserve both before regenerating.")
    doc = application.OpenDocumentFile(src)
    try:
        transaction = DB.Transaction(doc, "Create paired test view")
        transaction.Start()
        kind = next(t for t in DB.FilteredElementCollector(doc).OfClass(DB.ViewFamilyType)
                    if t.ViewFamily == DB.ViewFamily.ThreeDimensional)
        view = DB.View3D.CreateIsometric(doc, kind.Id)
        view.Name = VIEW
        view.DetailLevel = DB.ViewDetailLevel.Fine
        view.IsSectionBoxActive = False
        transaction.Commit()
        scope, baseline = choose_passage(doc, view)
        with open(os.path.join(directory, "pair-scope.json"), "w", encoding="utf-8") as out:
            json.dump(scope, out, indent=2)
        save = DB.SaveAsOptions()
        save.OverwriteExistingFile = False
        doc.SaveAs(paths[0], save)
        baseline_report = report(doc, scope, DEFAULT_MM)
        change = DB.Transaction(doc, "Add the single paired-test obstruction")
        change.Start()
        obstacle = add_obstruction(doc, scope, baseline)
        change.Commit()
        doc.SaveAs(paths[1], save)
        obstructed_report = report(doc, scope, DEFAULT_MM)
        for data in (baseline_report, obstructed_report):
            export_report(data, os.path.join(directory, "reports"))
        expected = obstructed_report["samples"]
        if (baseline_report["result"] != "Pass" or obstructed_report["result"] != "Fail"
            or not expected or any(row["left"]["unique_id"] != obstacle.UniqueId for row in expected)
            or abs(obstructed_report["clear_mm"] - 760) > EPS_MM):
            raise ValueError("The paired measurements did not meet the test oracle.")
        return [baseline_report["result"], baseline_report["clear_mm"],
                obstructed_report["result"], obstructed_report["clear_mm"], scope["room"]]
    finally:
        doc.Close(False)


def choose_passage(doc, view):
    rooms = [r for r in DB.FilteredElementCollector(doc).OfCategory(DB.BuiltInCategory.OST_Rooms)
             .WhereElementIsNotElementType() if r.Area > 4 and isinstance(r.Location, DB.LocationPoint)]
    def room_label(room):
        return room.get_Parameter(DB.BuiltInParameter.ROOM_NAME).AsString() or "Unnamed room"

    rooms.sort(key=lambda r: (not any(term in room_label(r).lower()
                                     for term in ("hall", "corridor", "entry", "vest")),
                              r.Area, room_label(r), r.UniqueId))
    for room in rooms:
        p = room.Location.Point
        for ox, oy in ((0,0), (300,0), (-300,0), (0,300), (0,-300),
                       (600,0), (-600,0), (0,600), (0,-600)):
            point = DB.XYZ(p.X + ft(ox), p.Y + ft(oy), room.Level.ProjectElevation)
            for axis in (DB.XYZ.BasisX, DB.XYZ.BasisY):
                scope = {"room": room_label(room), "room_unique_id": room.UniqueId, "view": VIEW,
                         "axis": coordinates(axis), "origin_internal_feet": coordinates(point),
                         "station_offsets_mm": OFFSET_MM, "probe_heights_mm": HEIGHT_MM}
                measured = samples(doc, view, scope)
                if not measured:
                    continue
                widths = [row["clear_mm"] for row in measured]
                if min(widths) < 1050 or max(widths) > 4500 or max(widths) - min(widths) > EPS_MM:
                    continue
                center = measured[4]
                if (max(row["right"]["distance_mm"] for row in measured)
                    - min(row["right"]["distance_mm"] for row in measured)) > EPS_MM:
                    continue
                if any(not isinstance(doc.GetElement(row[side]["unique_id"]), DB.Wall)
                       for row in measured for side in ("left", "right")):
                    continue
                shift = ft(center["right"]["distance_mm"] - 400)
                origin = point.Add(axis.Multiply(shift))
                if not room.IsPointInRoom(origin.Add(DB.XYZ.BasisZ.Multiply(ft(450)))):
                    continue
                scope["origin_internal_feet"] = coordinates(origin)
                final = samples(doc, view, scope)
                if final and min(row["clear_mm"] for row in final) >= 1050:
                    return scope, final
    raise ValueError("No stable wall-to-wall section was found in the sample's enclosed rooms.")


def add_obstruction(doc, scope, baseline):
    point = xyz(scope["origin_internal_feet"])
    axis = xyz(scope["axis"])
    tangent = DB.XYZ.BasisZ.CrossProduct(axis)
    witness = baseline[4]
    left = ft(-witness["left"]["distance_mm"] + 1)
    edge = ft(witness["right"]["distance_mm"] - 760)
    end = ft(280)
    vertices = [point.Add(axis.Multiply(along)).Add(tangent.Multiply(across))
                for along, across in ((left, -end), (edge, -end), (edge, end), (left, end))]
    loop = DB.CurveLoop()
    for index, start in enumerate(vertices):
        loop.Append(DB.Line.CreateBound(start, vertices[(index + 1) % 4]))
    loops = List[DB.CurveLoop]()
    loops.Add(loop)
    shape = DB.GeometryCreationUtilities.CreateExtrusionGeometry(loops, DB.XYZ.BasisZ, ft(1050))
    data = List[DB.GeometryObject]()
    data.Add(shape)
    obj = DB.DirectShape.CreateElement(doc, DB.ElementId(DB.BuiltInCategory.OST_GenericModel))
    obj.Name = "UD paired test - added passage obstruction"
    obj.ApplicationId = "UD.Paired.ClearWidth"
    obj.ApplicationDataId = "paired-obstruction"
    obj.SetShape(data)
    return obj
