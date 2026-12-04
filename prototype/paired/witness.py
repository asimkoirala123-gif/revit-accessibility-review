"""Resolve the recorded Revit face references directly, without casting rays."""

import json
import math
import os

import clr
clr.AddReference("RevitAPI")
clr.AddReference("RevitServices")
from Autodesk.Revit import DB
from RevitServices.Persistence import DocumentManager


def check_faces(doc, folder):
    stem = os.path.splitext(os.path.basename(doc.PathName))[0]
    with open(os.path.join(folder, "reports", stem + ".json"), encoding="utf-8") as stream:
        recorded = json.load(stream)
    spans = []
    for row in recorded["samples"]:
        faces = []
        for side in ("left", "right"):
            contact = row[side]
            ref = DB.Reference.ParseFromStableRepresentation(doc, contact["stable_reference"])
            element = doc.GetElement(ref.ElementId)
            face = element.GetGeometryObjectFromReference(ref)
            if element.UniqueId != contact["unique_id"] or not isinstance(face, DB.PlanarFace):
                raise ValueError("The stored face reference could not be reproduced: " + stem)
            faces.append(face)
        left, right = faces
        if abs(left.FaceNormal.DotProduct(right.FaceNormal)) < 0.99999:
            raise ValueError("The recorded faces are not parallel: " + stem)
        width = DB.UnitUtils.ConvertFromInternalUnits(
            abs(right.Origin.Subtract(left.Origin).DotProduct(left.FaceNormal)), DB.UnitTypeId.Millimeters)
        if not math.isclose(width, row["clear_mm"], abs_tol=0.1):
            raise ValueError("The plane separation differs from the ray result: " + stem)
        spans.append({"station_mm": row["station_mm"], "height_mm": row["height_mm"],
                      "face_to_face_mm": width})
    if len(spans) != 9:
        raise ValueError("Expected nine face pairs: " + stem)
    return {"model": recorded["model"], "saved_rvt_sha256": recorded["saved_rvt_sha256"],
            "revit": doc.Application.VersionBuild, "measurements": spans,
            "min_face_to_face_mm": min(row["face_to_face_mm"] for row in spans)}


active = DocumentManager.Instance.CurrentDBDocument
if os.path.basename(active.PathName) != "Passage_Obstructed.rvt":
    raise ValueError("Open Passage_Obstructed.rvt before running the face witness.")
directory = os.path.dirname(active.PathName)
baseline = active.Application.OpenDocumentFile(os.path.join(directory, "Passage_Baseline.rvt"))
try:
    result = {"method": "Resolve saved face references and independently dimension parallel plane separation",
              "models": [check_faces(baseline, directory), check_faces(active, directory)]}
    with open(os.path.join(directory, "reports", "face-witness.json"), "w", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    OUT = [row["min_face_to_face_mm"] for row in result["models"]]
finally:
    baseline.Close(False)
