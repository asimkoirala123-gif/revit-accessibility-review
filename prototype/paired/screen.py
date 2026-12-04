"""Read one marked passage from two saved copies of a published Revit model."""
import csv
import hashlib
import json
import math
import os
from datetime import datetime, timezone

import clr
clr.AddReference("RevitAPI")
from Autodesk.Revit import DB
from System.Collections.Generic import List

VIEW = "UD Paired - Clearance Evidence"
SOURCE = "https://www.access-board.gov/ada/#ada-403_5_1"
DEFAULT_MM = 915.0
EPS_MM = 0.1
OFFSET_MM = (-125, 0, 125)
HEIGHT_MM = (75, 450, 900)
GEOMETRIC_CATEGORIES = (
    DB.BuiltInCategory.OST_Walls, DB.BuiltInCategory.OST_Doors,
    DB.BuiltInCategory.OST_Windows, DB.BuiltInCategory.OST_GenericModel,
    DB.BuiltInCategory.OST_Casework, DB.BuiltInCategory.OST_Furniture,
    DB.BuiltInCategory.OST_FurnitureSystems, DB.BuiltInCategory.OST_PlumbingFixtures,
    DB.BuiltInCategory.OST_MechanicalEquipment, DB.BuiltInCategory.OST_SpecialityEquipment,
    DB.BuiltInCategory.OST_Columns, DB.BuiltInCategory.OST_StructuralColumns,
    DB.BuiltInCategory.OST_StructuralFraming, DB.BuiltInCategory.OST_Stairs,
    DB.BuiltInCategory.OST_Ramps, DB.BuiltInCategory.OST_StairsRailing,
    DB.BuiltInCategory.OST_Floors, DB.BuiltInCategory.OST_Ceilings,
)


def ft(value):
    return DB.UnitUtils.ConvertToInternalUnits(value, DB.UnitTypeId.Millimeters)


def mm(value):
    return DB.UnitUtils.ConvertFromInternalUnits(value, DB.UnitTypeId.Millimeters)


def xyz(values):
    return DB.XYZ(*values)


def coordinates(point):
    return [point.X, point.Y, point.Z]


def make_intersector(view):
    categories = List[DB.BuiltInCategory]()
    for category in GEOMETRIC_CATEGORIES:
        categories.Add(category)
    return DB.ReferenceIntersector(DB.ElementMulticategoryFilter(categories),
                                   DB.FindReferenceTarget.Face, view)


def hit(doc, intersector, origin, direction):
    result = intersector.FindNearest(origin, direction)
    if result is None:
        return None
    ref = result.GetReference()
    element = doc.GetElement(ref.ElementId)
    if element is None:
        return None
    face = element.GetGeometryObjectFromReference(ref)
    if not isinstance(face, DB.PlanarFace) or abs(face.FaceNormal.DotProduct(direction)) < 0.99999:
        return None
    point = origin.Add(direction.Multiply(result.Proximity))
    # Independent distance calculation on the referenced plane.
    plane_distance = abs(face.Origin.Subtract(origin).DotProduct(face.FaceNormal))
    if abs(mm(plane_distance - result.Proximity)) > EPS_MM:
        return None
    return {"unique_id": element.UniqueId, "element_id": str(element.Id),
            "category": element.Category.Name if element.Category else "",
            "point_internal_feet": coordinates(point), "distance_mm": mm(result.Proximity),
            "plane_projection_mm": mm(plane_distance),
            "stable_reference": ref.ConvertToStableRepresentation(doc)}


def samples(doc, view, scope):
    anchor = xyz(scope["origin_internal_feet"])
    normal = xyz(scope["axis"])
    tangent = DB.XYZ.BasisZ.CrossProduct(normal)
    rays = make_intersector(view)
    try:
        rows = []
        for station in OFFSET_MM:
            for height in HEIGHT_MM:
                point = anchor.Add(tangent.Multiply(ft(station))).Add(DB.XYZ.BasisZ.Multiply(ft(height)))
                left = hit(doc, rays, point, normal.Negate())
                right = hit(doc, rays, point, normal)
                if left is None or right is None:
                    return []
                rows.append({"station_mm": station, "height_mm": height,
                             "clear_mm": left["distance_mm"] + right["distance_mm"],
                             "plane_projection_span_mm": left["plane_projection_mm"] + right["plane_projection_mm"],
                             "left": left, "right": right})
        return rows
    finally:
        rays.Dispose()


def view_for(doc):
    return next((view for view in DB.FilteredElementCollector(doc).OfClass(DB.View3D)
                 if not view.IsTemplate and view.Name == VIEW), None)


def classify(value, limit):
    if value is None:
        return "Unable to verify"
    if value - EPS_MM >= limit:
        return "Pass"
    if value + EPS_MM < limit:
        return "Fail"
    return "Unable to verify"


def report(doc, scope, limit):
    if not math.isfinite(limit) or not 300 <= limit <= 4000:
        raise ValueError("Enter a minimum clear width between 300 and 4000 mm.")
    v = view_for(doc)
    samples_read = samples(doc, v, scope) if v is not None else []
    width = min(row["clear_mm"] for row in samples_read) if samples_read else None
    with open(doc.PathName, "rb") as model:
        digest = hashlib.sha256()
        for block in iter(lambda: model.read(1048576), b""):
            digest.update(block)
    status = classify(width, limit)
    return {
        "model": os.path.basename(doc.PathName), "saved_rvt_sha256": digest.hexdigest(),
        "screen_graph_embedded_source_sha256": SCREEN_HASH,
        "revit": doc.Application.VersionBuild, "run_utc": datetime.now(timezone.utc).isoformat(),
        "rule": "ADA ordinary walking-surface clear width, comparison only" if limit == DEFAULT_MM
                else "User-selected clear-width comparison",
        "source": SOURCE if limit == DEFAULT_MM else None,
        "minimum_mm": limit, "numeric_margin_mm": EPS_MM,
        "clear_mm": width, "result": status, "model_modified_before_screen": doc.IsModified,
        "scope": scope, "samples": samples_read,
        "limitations": "Fixed measured section, nine rays, local geometry only. "
                       "Rays exclude linked models and unlisted categories. "
                       "Exceptions, whole-route accessibility and legal applicability are outside the screen."
    }


def export_report(data, folder):
    os.makedirs(folder, exist_ok=True)
    stem = os.path.splitext(data["model"])[0]
    output = os.path.join(folder, stem)
    with open(output + ".json", "w", encoding="utf-8") as out:
        json.dump(data, out, indent=2)
    with open(output + ".csv", "w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["model", "result", "measured_min_mm", "criterion_mm",
                         "station_mm", "height_mm", "measured_section_mm", "left_unique_id", "right_unique_id"])
        for row in data["samples"] or [None]:
            writer.writerow([data["model"], data["result"], data["clear_mm"], data["minimum_mm"]]
                            + ([row["station_mm"], row["height_mm"], row["clear_mm"],
                                row["left"]["unique_id"], row["right"]["unique_id"]] if row else [""] * 5))
    return output + ".json", output + ".csv"


def settings_dialog(scope):
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Drawing import Point, Size
    from System.Windows.Forms import (Button, DialogResult, Form, FormBorderStyle, FormStartPosition,
                                      Label, NumericUpDown)
    from System import Decimal

    window = Form()
    window.Text = "Accessibility screening parameters"
    window.ClientSize = Size(548, 243)
    window.StartPosition = FormStartPosition.CenterScreen
    window.FormBorderStyle = FormBorderStyle.FixedDialog
    window.MaximizeBox = False
    window.MinimizeBox = False
    window.TopMost = True
    lines = Label()
    lines.Text = ("Test area: " + scope["room"] + "\n\n"
                  "Reference: ADA 403.5.1 ordinary walking surface (915 mm).\n"
                  "Changing the value runs a user-defined comparison.\n"
                  "The report covers a fixed passage section and its nine measurements.")
    lines.Location = Point(20, 18)
    lines.Size = Size(510, 111)
    window.Controls.Add(lines)
    label = Label()
    label.Text = "Minimum clear width (mm)"
    label.Location = Point(20, 147)
    label.Size = Size(215, 25)
    window.Controls.Add(label)
    minimum = NumericUpDown()
    minimum.Minimum = Decimal(300)
    minimum.Maximum = Decimal(4000)
    minimum.DecimalPlaces = 1
    minimum.Value = Decimal(915)
    minimum.Location = Point(235, 144)
    minimum.Width = 108
    window.Controls.Add(minimum)
    run = Button()
    run.Text = "Run and save report"
    run.DialogResult = DialogResult.OK
    run.Location = Point(324, 194)
    run.Size = Size(144, 31)
    window.Controls.Add(run)
    cancel = Button()
    cancel.Text = "Cancel"
    cancel.DialogResult = DialogResult.Cancel
    cancel.Location = Point(474, 194)
    cancel.Size = Size(63, 31)
    window.Controls.Add(cancel)
    window.AcceptButton = run
    window.CancelButton = cancel
    try:
        return float(Decimal.ToDouble(minimum.Value)) if window.ShowDialog() == DialogResult.OK else None
    finally:
        window.Dispose()
