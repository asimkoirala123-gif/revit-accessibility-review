"""Read the marked entrance mock-up in a saved Revit test model."""

import csv
import hashlib
import json
import math
import os
from datetime import datetime, timezone

import clr
clr.AddReference("RevitAPI")
from Autodesk.Revit import DB

APP_ID = "UD.Paired.Entrance"
SOURCE = "https://ebps.kathmandu.gov.np/UploadFiles/NBC206Amended.pdf"
DEFAULTS = {"short_ratio": 8.0, "long_ratio": 12.0, "rise_break_mm": 450.0,
            "ramp_width_mm": 1000.0, "landing_depth_mm": 1200.0,
            "door_width_mm": 900.0, "threshold_mm": 12.0}
EPS_MM = 0.1
EPS_PCT = 0.01
ROLES = ("ramp", "landing", "open_leaf", "stop", "sill")


def mm(value):
    unit = DB.UnitTypeId.Millimeters if hasattr(DB, "UnitTypeId") else DB.DisplayUnitType.DUT_MILLIMETERS
    return DB.UnitUtils.ConvertFromInternalUnits(value, unit)


def tagged_objects(doc):
    result = {role: [] for role in ROLES}
    for obj in DB.FilteredElementCollector(doc).OfClass(DB.DirectShape):
        if obj.ApplicationId == APP_ID and obj.ApplicationDataId in result:
            result[obj.ApplicationDataId].append(obj)
    return {role: objects[0] for role, objects in result.items() if len(objects) == 1}


def geometry(obj):
    options = DB.Options()
    options.ComputeReferences = True
    solids = [solid for solid in obj.get_Geometry(options) if isinstance(solid, DB.Solid) and solid.Volume > 0]
    if len(solids) != 1 or any(not isinstance(face, DB.PlanarFace) for face in solids[0].Faces):
        return None
    solid = solids[0]
    upward = [face for face in solid.Faces if face.FaceNormal.Z > 0.5]
    if len(upward) != 1:
        return None
    face = upward[0]
    points = sorted({tuple(mm(value) for value in (v.X, v.Y, v.Z))
                     for loop in face.EdgeLoops for edge in loop for v in edge.Tessellate()})
    if len(points) != 4 or abs(face.FaceNormal.Y) > 0.00001:
        return None
    return {"element_id": str(obj.Id), "unique_id": obj.UniqueId, "top_vertices_mm": points,
            "top_normal": [face.FaceNormal.X, face.FaceNormal.Y, face.FaceNormal.Z],
            "stable_top_face": face.Reference.ConvertToStableRepresentation(obj.Document) if face.Reference else None}


def axis_range(evidence, axis):
    values = [point[axis] for point in evidence["top_vertices_mm"]]
    return min(values), max(values)


def span(evidence, axis):
    low, high = axis_range(evidence, axis)
    return high - low


def add_finding(rows, key, value, limit, clause, unit, objects, maximum=False):
    tolerance = EPS_PCT if unit == "%" else EPS_MM
    signed_margin = None if value is None or limit is None else (limit - value if maximum else value - limit)
    result = "Unable to verify"
    if signed_margin is not None and signed_margin >= tolerance:
        result = "Pass"
    elif signed_margin is not None and signed_margin < -tolerance:
        result = "Fail"
    rows.append({"check": key, "result": result, "measured": value, "limit": limit, "unit": unit,
                 "comparison": "maximum" if maximum else "minimum", "margin": tolerance,
                 "clause": clause, "geometry_roles": objects})


def entrance_report(doc, settings):
    if (set(settings) != set(DEFAULTS) or any(not math.isfinite(v) or v <= 0 for v in settings.values())
            or settings["short_ratio"] > settings["long_ratio"]):
        raise ValueError("Enter positive finite settings and keep the short-rise ratio denominator at or below the long-rise denominator.")
    objects = tagged_objects(doc)
    evidence = {role: geometry(obj) for role, obj in objects.items()}
    ramp, landing, leaf, stop, sill = (evidence.get(role) for role in ROLES)
    landing_ok = landing and span(landing, 2) <= EPS_MM
    rise = span(ramp, 2) if ramp else None
    run = span(ramp, 0) if ramp else None
    slope = 100 * rise / run if run and rise is not None else None
    # Defer on the rise break when measurement tolerance could change the applicable ratio.
    slope_limit = None
    if rise is not None:
        rise_break = settings["rise_break_mm"]
        if abs(rise - rise_break) > EPS_MM or settings["short_ratio"] == settings["long_ratio"]:
            ratio = settings["short_ratio"] if rise <= rise_break else settings["long_ratio"]
            slope_limit = 100 / ratio
    ramp_to_landing = (ramp and landing_ok
                       and abs(axis_range(ramp, 0)[1] - axis_range(landing, 0)[0]) <= EPS_MM
                       and abs(axis_range(ramp, 2)[1] - axis_range(landing, 2)[1]) <= EPS_MM)
    leaf_pose_ok = (leaf and stop and span(leaf, 0) > 5 * span(leaf, 1)
                    and span(leaf, 2) <= EPS_MM and span(stop, 2) <= EPS_MM
                    and abs(axis_range(leaf, 0)[0] - axis_range(stop, 0)[0]) <= EPS_MM
                    and abs(axis_range(leaf, 2)[1] - axis_range(stop, 2)[1]) <= EPS_MM)
    width = axis_range(stop, 1)[0] - axis_range(leaf, 1)[1] if leaf_pose_ok else None
    sill_ok = (sill and landing_ok and span(sill, 2) <= EPS_MM
               and abs(axis_range(sill, 0)[0] - axis_range(landing, 0)[1]) <= EPS_MM)
    threshold = axis_range(sill, 2)[1] - axis_range(landing, 2)[1] if sill_ok else None
    rows = []
    add_finding(rows, "ramp_running_slope_pct", slope, slope_limit, "NBC 206:2024 §5.2 A", "%", ["ramp"], True)
    add_finding(rows, "ramp_clear_width_mm", span(ramp, 1) if ramp else None, settings["ramp_width_mm"],
                "NBC 206:2024 §5.2 A", "mm", ["ramp"])
    add_finding(rows, "top_landing_depth_mm", span(landing, 0) if ramp_to_landing else None,
                settings["landing_depth_mm"], "NBC 206:2024 §5.2 A", "mm", ["ramp", "landing"])
    add_finding(rows, "main_door_clear_width_mm", width if width is not None and width > 0 else None,
                settings["door_width_mm"], "NBC 206:2024 §5.2 B", "mm", ["open_leaf", "stop"])
    add_finding(rows, "threshold_height_mm", threshold if threshold is not None and threshold >= 0 else None,
                settings["threshold_mm"], "NBC 206:2024 §5.2 B", "mm", ["landing", "sill"], True)
    for row in rows:
        row["element_ids"] = [str(objects[role].Id) for role in row["geometry_roles"] if role in objects]
    digest = hashlib.sha256()
    with open(doc.PathName, "rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    return {"model": os.path.basename(doc.PathName), "saved_rvt_sha256": digest.hexdigest(),
            "embedded_graph_source_sha256": SCREEN_HASH, "revit": doc.Application.VersionBuild,
            "run_utc": datetime.now(timezone.utc).isoformat(), "model_modified": doc.IsModified,
            "profile": "Draft NBC §5.2 Category 2" if settings == DEFAULTS else "User-set comparison",
            "source": SOURCE, "settings": settings, "ramp_rise_mm": rise, "ramp_run_mm": run,
            "evidence": evidence, "findings": rows,
            "scope": "Tagged entrance mock-up only. Ramp width is the clear deck between modeled edges. "
                     "Door uses the explicitly modeled 90-degree leaf and stop. Only the top landing is checked. "
                     "The rise break and gradient ratios are draft interpretations. Site, egress and code applicability require review."}


def export_entrance(data, folder):
    os.makedirs(folder, exist_ok=True)
    stem = os.path.splitext(data["model"])[0]
    if data["settings"] != DEFAULTS:
        key = json.dumps(data["settings"], sort_keys=True).encode()
        stem += "_custom_" + hashlib.sha256(key).hexdigest()[:12]
    base = os.path.join(folder, stem)
    with open(base + ".json", "w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
    fields = ("check", "result", "measured", "limit", "unit", "comparison", "margin", "clause", "element_ids")
    with open(base + ".csv", "w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields, extrasaction="ignore")
        writer.writeheader()
        for row in data["findings"]:
            writer.writerow(dict(row, element_ids=" ".join(row["element_ids"])))
    return [base + ".json", base + ".csv"]


def entrance_dialog():
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System import Decimal
    from System.Drawing import Point, Size
    from System.Windows.Forms import Button, DialogResult, Form, FormStartPosition, Label, NumericUpDown

    fields = (("short_ratio", "Short-rise ramp slope 1:N", 1, 100),
              ("long_ratio", "Long-rise ramp slope 1:N", 1, 100),
              ("rise_break_mm", "Short-rise upper limit (mm)", 1, 2000),
              ("ramp_width_mm", "Ramp clear width minimum (mm)", 1, 5000),
              ("landing_depth_mm", "Top landing depth minimum (mm)", 1, 5000),
              ("door_width_mm", "Main door clear width minimum (mm)", 1, 5000),
              ("threshold_mm", "Threshold height maximum (mm)", 0.1, 100))
    form = Form()
    form.Text = "Entrance accessibility parameters"
    form.ClientSize = Size(505, 330)
    form.StartPosition = FormStartPosition.CenterScreen
    form.TopMost = True
    form.MaximizeBox = False
    form.MinimizeBox = False
    summary = Label()
    summary.Text = "Draft NBC 206:2024 §5.2 A/B | Category 2 demonstration"
    summary.Location, summary.Size = Point(15, 14), Size(470, 22)
    form.Controls.Add(summary)
    inputs = {}
    for index, (key, label_text, minimum, maximum) in enumerate(fields):
        y = 43 + index * 33
        label = Label()
        label.Text = label_text
        label.Location, label.Size = Point(15, y + 3), Size(320, 22)
        value = NumericUpDown()
        value.Minimum, value.Maximum = Decimal(float(minimum)), Decimal(float(maximum))
        value.DecimalPlaces, value.Value = 1, Decimal(DEFAULTS[key])
        value.Location, value.Size = Point(342, y), Size(130, 26)
        form.Controls.Add(label)
        form.Controls.Add(value)
        inputs[key] = value
    run = Button()
    run.Text, run.DialogResult = "Run and save reports", DialogResult.OK
    run.Location, run.Size = Point(250, 283), Size(145, 29)
    cancel = Button()
    cancel.Text, cancel.DialogResult = "Cancel", DialogResult.Cancel
    cancel.Location, cancel.Size = Point(402, 283), Size(70, 29)
    form.Controls.Add(run)
    form.Controls.Add(cancel)
    form.AcceptButton, form.CancelButton = run, cancel
    try:
        if form.ShowDialog() == DialogResult.OK:
            return {key: Decimal.ToDouble(value.Value) for key, value in inputs.items()}
    finally:
        form.Dispose()
