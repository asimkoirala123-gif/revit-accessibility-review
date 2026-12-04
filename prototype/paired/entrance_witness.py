"""Independently measure marked objects from face planes and line edges in Revit."""

import json
import math


def metric(value):
    return DB.UnitUtils.ConvertFromInternalUnits(value, DB.UnitTypeId.Millimeters)


def planes(solid, axis):
    return sorted(face.Origin.DotProduct(axis) for face in solid.Faces
                  if isinstance(face, DB.PlanarFace) and abs(face.FaceNormal.DotProduct(axis)) > 0.999999)


def witness(model):
    solids = {}
    ids = {}
    for obj in DB.FilteredElementCollector(model).OfClass(DB.DirectShape):
        if obj.ApplicationId == APP_ID:
            role = obj.ApplicationDataId
            candidates = [item for item in obj.get_Geometry(DB.Options()) if
                          isinstance(item, DB.Solid) and item.Volume > 0]
            if len(candidates) != 1 or role in solids:
                raise ValueError("Cannot witness element " + str(obj.Id))
            solids[role], ids[role] = candidates[0], str(obj.Id)
    ramp = solids["ramp"]
    top = max((face for face in ramp.Faces if isinstance(face, DB.PlanarFace)),
              key=lambda face: face.FaceNormal.Z)
    angle = math.atan2(abs(top.FaceNormal.X), top.FaceNormal.Z)
    ramp_side = max(edge.AsCurve().Length for loop in top.EdgeLoops for edge in loop)
    x, y, z = DB.XYZ.BasisX, DB.XYZ.BasisY, DB.XYZ.BasisZ
    left, right = planes(ramp, y)
    bottom, front = planes(solids["landing"], x)
    leaf = planes(solids["open_leaf"], y)[-1]
    stop = planes(solids["stop"], y)[0]
    sill = planes(solids["sill"], z)[-1]
    floor = planes(solids["landing"], z)[-1]
    return {"model": os.path.basename(model.PathName), "revit": model.Application.VersionBuild, "element_ids": ids,
            "ramp_rise_mm": metric(ramp_side * math.sin(angle)), "ramp_run_mm": metric(ramp_side * math.cos(angle)),
            "ramp_running_slope_pct": 100 * math.tan(angle), "ramp_clear_width_mm": metric(right - left),
            "top_landing_depth_mm": metric(front - bottom), "main_door_clear_width_mm": metric(stop - leaf),
            "threshold_height_mm": metric(sill - floor)}


directory = os.path.dirname(doc.PathName)
result = []
for filename in WITNESS_MODELS:
    path = os.path.join(directory, filename)
    model = next((candidate for candidate in app.Documents if candidate.PathName == path), None)
    opened = model is None
    model = app.OpenDocumentFile(path) if opened else model
    try:
        result.append(witness(model))
    finally:
        if opened:
            model.Close(False)
report_directory = os.path.join(directory, WITNESS_REPORT_FOLDER)
os.makedirs(report_directory, exist_ok=True)
with open(os.path.join(report_directory, "independent-face-measurements.json"), "w", encoding="utf-8") as stream:
    json.dump(result, stream, indent=2)
OUT = result
