"""Add a controlled entrance mock-up to two derivatives of the Autodesk RVT."""

from System.Collections.Generic import List

PART_NAMES = {"ramp": "Ramp deck", "landing": "Top landing", "open_leaf": "Door leaf held at 90 degrees",
              "stop": "Opposing door stop", "sill": "Door threshold"}
BASELINE_FILE = "Entrance_Baseline.rvt"
VARIANT_FILE = "Entrance_Barriers.rvt"


def point(x, y, z):
    return DB.XYZ(*[DB.UnitUtils.ConvertToInternalUnits(v, DB.UnitTypeId.Millimeters)
                    for v in (x + 30000, y + 16000, z)])


def solid_from_profile(vertices, direction, thickness):
    profile = DB.CurveLoop()
    for start, end in zip(vertices, vertices[1:] + vertices[:1]):
        profile.Append(DB.Line.CreateBound(start, end))
    profiles = List[DB.CurveLoop]()
    profiles.Add(profile)
    return DB.GeometryCreationUtilities.CreateExtrusionGeometry(
        profiles, direction, DB.UnitUtils.ConvertToInternalUnits(thickness, DB.UnitTypeId.Millimeters))


def box(x0, x1, y0, y1, z0, z1):
    return solid_from_profile([point(x, y, z0) for x, y in
                               ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], DB.XYZ.BasisZ, z1 - z0)


def parts(run, ramp_width, landing, door, threshold):
    return {"ramp": solid_from_profile([point(x, -ramp_width / 2, z) for x, z in
                                        ((-run, -140), (0, 400), (0, 540), (-run, 0))],
                                       DB.XYZ.BasisY, ramp_width),
            "landing": box(0, landing, -750, 750, 400, 540),
            "open_leaf": box(landing, landing + 950, -door / 2 - 45, -door / 2, 540, 2640),
            "stop": box(landing, landing + 120, door / 2, door / 2 + 50, 540, 2640),
            "sill": box(landing, landing + 120, -door / 2, door / 2, 540, 540 + threshold)}


def update_parts(doc, shapes, existing):
    for role, solid in shapes.items():
        if role not in existing:
            element = DB.DirectShape.CreateElement(doc, DB.ElementId(DB.BuiltInCategory.OST_GenericModel))
            element.Name = "UD Entrance - " + PART_NAMES[role]
            element.ApplicationId = APP_ID
            element.ApplicationDataId = role
            existing[role] = element
        geometry_set = List[DB.GeometryObject]()
        geometry_set.Add(solid)
        existing[role].SetShape(geometry_set)


def create_entrance_pair(app, folder, names=(BASELINE_FILE, VARIANT_FILE),
                         cases=((7200, 1100, 1350, 960, 6), (5400, 940, 1050, 840, 20))):
    source = os.path.join(folder, "Autodesk_Basic_Source.rvt")
    destinations = [os.path.join(folder, file) for file in names]
    if any(os.path.isfile(path) for path in destinations):
        raise ValueError("Preserve the existing entrance pair before recreating it.")
    doc = app.OpenDocumentFile(source)
    try:
        existing = {}
        options = DB.SaveAsOptions()
        for index, (dimensions, path) in enumerate(zip(cases, destinations)):
            with DB.Transaction(doc, "Model controlled entrance " + str(index + 1)) as transaction:
                transaction.Start()
                try:
                    update_parts(doc, parts(*dimensions), existing)
                    if index == 0:
                        kind = next(t for t in DB.FilteredElementCollector(doc).OfClass(DB.ViewFamilyType)
                                    if t.ViewFamily == DB.ViewFamily.ThreeDimensional)
                        view = DB.View3D.CreateIsometric(doc, kind.Id)
                        view.Name = "UD Entrance - Ramp and Door"
                        box_bounds = DB.BoundingBoxXYZ()
                        box_bounds.Min, box_bounds.Max = point(-7900, -1650, -250), point(2750, 1650, 3000)
                        view.SetSectionBox(box_bounds)
                        view.IsSectionBoxActive = True
                        DB.StartingViewSettings.GetStartingViewSettings(doc).ViewId = view.Id
                    transaction.Commit()
                except Exception:
                    transaction.RollBack()
                    raise
            doc.SaveAs(path, options)
        return destinations
    finally:
        doc.Close(False)
