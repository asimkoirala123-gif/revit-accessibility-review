"""Score audited fixture checks and create independent Revit review views."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

CONTEXT_TRANSPARENCY = 45


def failed_approaches(audit, evidence):
    """Find a reachable stop on the corridor side of each failed destination door."""
    if not evidence:
        return {}
    radius = audit["route_diameter_mm"] / 2
    stops = {}
    for name, side, _, _, _ in PORTALS:
        if side == "west" or audit["routes"].get(name, {}).get("result") != "Fail":
            continue
        leaf = evidence[name + "/open leaf"]["bounds_mm"]
        stop = evidence[name + "/opposite stop"]["bounds_mm"]
        section = evidence[side + "-segment-0"]["bounds_mm"]
        y = section[1] - radius - 60 if side == "north" else section[3] + radius + 60
        stops[name] = ((leaf[2] + stop[0]) / 2, y)
    if not stops:
        return {}
    obstacles = [item["bounds_mm"] for item in evidence.values()]
    return route_paths(frontier(ROUTE_FLOOR, obstacles, [(radius, radius)],
                                [audit["start_mm"], *stops.values()], ROUTE_MARGIN_MM),
                       audit["start_mm"], stops)


def score_rows(rows):
    counts = {state: sum(row["result"] == state for row in rows)
              for state in ("Pass", "Fail", "Unable to verify")}
    counts["total"] = len(rows)
    counts["score_pct"] = round(100 * counts["Pass"] / len(rows), 1) if rows else None
    return counts


def review_row(label, location, result, correction, elements=()):
    return {"check": label, "location": location, "result": result, "action": correction,
            "unique_ids": list(elements)}


def health_review(doc):
    audit = audit_routes(doc)
    evidence = {item["mark"]: item for item in audit["evidence"]}
    rows = []
    for name, outcome in audit["routes"].items():
        action = ("Verified centerline in the route evidence." if outcome["result"] == "Pass" else
                  "Review the clearances along this route. A route result alone does not identify which element to move.")
        rows.append(review_row("800 mm interior route", name, outcome["result"], action))
    turn = audit["turning"]
    rows.append(review_row("1,500 mm turning space", "Accessible WC", turn["result"],
                           "Verified turning center in the report." if turn["result"] == "Pass" else
                           "Review the fixture layout and test an unobstructed turning area."))
    if evidence:
        for name, side, _, _, limit in PORTALS:
            if name == "Staff / store":
                continue
            leaf, stop = (evidence[name + "/" + role] for role in ("open leaf", "opposite stop"))
            axis = 1 if side == "west" else 0
            measured = stop["bounds_mm"][axis] - leaf["bounds_mm"][axis + 2]
            result = threshold_status(measured, limit, ROUTE_MARGIN_MM)
            action = "Measured {:.0f} mm clear; screening minimum {:.0f} mm.".format(measured, limit)
            if result == "Fail":
                action += " Widen the opening by at least {:.0f} mm at the modeled 90ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â° door position.".format(limit - measured)
            rows.append(review_row("Door clear width", name, result, action,
                                   (leaf["unique_id"], stop["unique_id"])))
        corridor = (CORRIDOR_X[0], evidence["south-segment-0"]["bounds_mm"][3], CORRIDOR_X[1],
                    evidence["north-segment-0"]["bounds_mm"][1])
        # Attribute the two separate fixture pinch points to their measured physical obstruction.
        for name in ("Main entry/open leaf", "corridor cabinet"):
            element = evidence[name]
            measured = corridor_width(corridor, [element["bounds_mm"]])
            result = threshold_status(measured, 1800, ROUTE_MARGIN_MM)
            action = "Measured {:.0f} mm clear at this section; draft comparison 1,800 mm.".format(measured)
            if result == "Fail":
                action += " Recover at least {:.0f} mm of clear width by relocating the obstruction or redesigning the opening.".format(
                    1800 - measured)
            rows.append(review_row("Corridor pinch point", name, result, action, (element["unique_id"],)))
    return {"mode": "Kathmandu interior fixture", "profiles": {"Draft Kathmandu geometry screen": rows},
            "failed_route_approaches_mm": failed_approaches(audit, evidence),
            "evidence": audit, "scope": audit["scope"]}, list(evidence.values())


def entrance_visual_review(doc, selected):
    data = profile_report(doc, selected)
    by_id = {row["element_id"]: row for row in data["evidence"].values() if row}
    rows = {profile["name"]: [
        review_row(row["label"], "Entrance assembly", row["result"], row["action"],
                   (by_id[key]["unique_id"] for key in row["element_ids"] if key in by_id))
        for row in profile["findings"]] for profile in data["profiles"]}
    return {"mode": "Autodesk entrance fixture", "profiles": rows, "evidence": data, "scope": data["scope"]}, list(by_id.values())


def view_settings(doc):
    types = list(DB.FilteredElementCollector(doc).OfClass(DB.ViewFamilyType))
    solid = next(element.Id for element in DB.FilteredElementCollector(doc).OfClass(DB.FillPatternElement)
                 if element.GetFillPattern().IsSolidFill and element.GetFillPattern().Target == DB.FillPatternTarget.Drafting)
    red = DB.Color(204, 26, 34)
    highlight = DB.OverrideGraphicSettings()
    highlight.SetProjectionLineColor(red).SetCutLineColor(red)
    highlight.SetProjectionLineWeight(6).SetCutLineWeight(6)
    highlight.SetSurfaceForegroundPatternId(solid).SetSurfaceForegroundPatternColor(red)
    highlight.SetCutForegroundPatternId(solid).SetCutForegroundPatternColor(red)
    fade = DB.OverrideGraphicSettings()
    gray = DB.Color(126, 131, 137)
    fade.SetSurfaceTransparency(CONTEXT_TRANSPARENCY).SetProjectionLineColor(gray).SetCutLineColor(gray)
    return types, highlight, fade


def aligned_bounds(elements):
    axes = ("X", "Y", "Z")
    boxes = [element.get_BoundingBox(None) for element in elements]
    boxes = [box for box in boxes if box is not None]
    return (DB.XYZ(*(min(getattr(box.Min, axis) for box in boxes) for axis in axes)),
            DB.XYZ(*(max(getattr(box.Max, axis) for box in boxes) for axis in axes)))


def plan_outline(doc, plan, element, highlight, z):
    box = element.get_BoundingBox(None)
    pad = to_internal(60)
    a, b = box.Min, box.Max
    corners = [DB.XYZ(x, y, z) for x, y in ((a.X-pad, a.Y-pad), (b.X+pad, a.Y-pad),
                                            (b.X+pad, b.Y+pad), (a.X-pad, b.Y+pad))]
    markers = []
    for start, end in zip(corners, corners[1:] + corners[:1]):
        line = doc.Create.NewDetailCurve(plan, DB.Line.CreateBound(start, end))
        plan.SetElementOverrides(line.Id, highlight)
        markers.append(str(line.Id))
    return markers


def plan_routes(doc, plan, approaches, highlight, z):
    scale = to_internal(1)
    result = {}
    for name, path in approaches.items():
        points = [DB.XYZ(x * scale, y * scale, z) for x, y in path]
        if len(points) < 2:
            continue
        end = points[-1]
        mark = 110 * scale
        segments = list(zip(points, points[1:]))
        segments.extend((end.Add(DB.XYZ(-mark, -y, 0)), end.Add(DB.XYZ(mark, y, 0))) for y in (mark, -mark))
        ids = []
        for a, b in segments:
            if a.DistanceTo(b) <= doc.Application.ShortCurveTolerance:
                continue
            detail = doc.Create.NewDetailCurve(plan, DB.Line.CreateBound(a, b))
            plan.SetElementOverrides(detail.Id, highlight)
            ids.append(str(detail.Id))
        result[name] = ids
    return result


def make_review_views(doc, evidence, failures, approaches):
    if doc.IsReadOnly:
        raise ValueError("A writable project is needed for review views.")
    types, highlight, fade = view_settings(doc)
    scope = [doc.GetElement(item["unique_id"]) for item in evidence]
    minimum, maximum = aligned_bounds(scope)
    padding = to_internal(850)
    low, high = minimum.Subtract(DB.XYZ(padding, padding, padding)), maximum.Add(DB.XYZ(padding, padding, padding))
    token = uuid4().hex[:6]
    with DB.Transaction(doc, "Create accessibility review views") as transaction:
        transaction.Start()
        try:
            three = DB.View3D.CreateIsometric(doc, next(t.Id for t in types if t.ViewFamily == DB.ViewFamily.ThreeDimensional))
            three.Name = "UD Review " + token + " - 3D"
            three.ViewTemplateId = DB.ElementId.InvalidElementId
            three.DisplayStyle = DB.DisplayStyle.Shading
            levels = sorted(DB.FilteredElementCollector(doc).OfClass(DB.Level), key=lambda item: item.ProjectElevation)
            level = min(levels, key=lambda item: abs(item.ProjectElevation - minimum.Z))
            floor_bounds = full_floor_section(doc, three, level, levels, [
                {"bounds_internal": [[point.X, point.Y, point.Z] for point in (minimum, maximum)]}])
            plan_type = next(t.Id for t in types if t.ViewFamily == DB.ViewFamily.FloorPlan)
            plan = DB.ViewPlan.Create(doc, plan_type, level.Id)
            plan.Name = "UD Review " + token + " - Plan"
            plan.ViewTemplateId = DB.ElementId.InvalidElementId
            plan.Scale = 50
            plan.CropBoxActive = True
            plan.CropBoxVisible = False
            z = level.ProjectElevation
            corners = [DB.XYZ(x, y, z) for x, y in ((low.X, low.Y), (high.X, low.Y),
                                                    (high.X, high.Y), (low.X, high.Y))]
            crop = DB.CurveLoop()
            for start, end in zip(corners, corners[1:] + corners[:1]):
                crop.Append(DB.Line.CreateBound(start, end))
            plan.GetCropRegionShapeManager().SetCropShape(crop)
            doc.Regenerate()
            red_ids = {doc.GetElement(uid).Id for uid in failures}
            fade_counts = {}
            for view in (three, plan):
                faded = 0
                elements = DB.FilteredElementCollector(doc, view.Id).WhereElementIsNotElementType().WhereElementIsViewIndependent()
                for element in elements:
                    category = element.Category
                    if (element.Id not in red_ids and category and category.CategoryType == DB.CategoryType.Model
                            and not isinstance(element, (DB.Level, DB.Grid, DB.BasePoint, DB.InternalOrigin))
                            and element.get_BoundingBox(None) is not None):
                        view.SetElementOverrides(element.Id, fade)
                        faded += 1
                for element_id in red_ids:
                    view.SetElementOverrides(element_id, highlight)
                fade_counts[view.Name] = faded
            markers = [marker for uid in failures for marker in plan_outline(doc, plan, doc.GetElement(uid), highlight, z)]
            route_lines = plan_routes(doc, plan, approaches, highlight, z)
            if transaction.Commit() != DB.TransactionStatus.Committed:
                raise ValueError("Revit did not commit the review views.")
        except Exception:
            if transaction.GetStatus() == DB.TransactionStatus.Started:
                transaction.RollBack()
            raise
    graphics = {}
    for view in (three, plan):
        checked = {}
        for eid in red_ids:
            color = view.GetElementOverrides(eid).ProjectionLineColor
            checked[str(eid)] = [color.Red, color.Green, color.Blue]
        graphics[view.Name] = {"id": str(view.Id), "red_overrides": checked, "faded_elements": fade_counts[view.Name],
                               "context_transparency_pct": CONTEXT_TRANSPARENCY}
    graphics[three.Name]["floor_section_internal"] = floor_bounds
    return {"views": graphics, "plan_marker_ids": markers, "plan_failed_route_line_ids": route_lines}


def run_visual_review(doc, create_views, show_summary=False):
    if not doc or not doc.PathName or not Path(doc.PathName).is_file():
        return ["Open a saved local test RVT."]
    if show_summary:
        from System.Windows import MessageBox
    if tagged_objects(doc):
        selected = selection_dialog()
        if not selected:
            return ["Cancelled."]
        report, evidence = entrance_visual_review(doc, selected)
    elif any((wall.get_Parameter(DB.BuiltInParameter.ALL_MODEL_MARK).AsString() or "").startswith(MARK)
             for wall in DB.FilteredElementCollector(doc).OfClass(DB.Wall)
             if wall.get_Parameter(DB.BuiltInParameter.ALL_MODEL_MARK)):
        report, evidence = health_review(doc)
    else:
        guidance = "Open the Kathmandu health-post fixture or the tagged Autodesk entrance test copy."
        if show_summary:
            MessageBox.Show(guidance, "Access Review")
        return [guidance]
    report["score"] = {name: score_rows(rows) for name, rows in report["profiles"].items()}
    failures = sorted({uid for rows in report["profiles"].values() for row in rows
                       if row["result"] == "Fail" for uid in row["unique_ids"]})
    report["red_element_unique_ids"] = failures
    if create_views and evidence:
        try:
            report.update(make_review_views(doc, evidence, failures, report.get("failed_route_approaches_mm", {})))
        except Exception as error:
            report["view_error"] = "{}: {}".format(type(error).__name__, error)
    output = Path(doc.PathName).parent / "visual-review-runs"
    os.makedirs(str(output), exist_ok=True)
    token = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid4().hex[:6]
    destination = output / ("review-" + token + ".json")
    findings = [dict(row, profile_id=name) for name, rows in report["profiles"].items() for row in rows]
    if create_views:
        try:
            report["revit_issue_schedule"] = create_revit_issue_schedule(doc, findings)
        except Exception as error:
            report["revit_issue_schedule_error"] = "{}: {}".format(type(error).__name__, error)
    attach_issue_schedule(report, destination.with_suffix(""), Path(doc.PathName).name, findings)
    with destination.open("w", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    if show_summary:
        summary = ["{}\n  {} pass, {} fail, {} unable to verify".format(
            name, counts["Pass"], counts["Fail"], counts["Unable to verify"])
            for name, counts in report["score"].items()]
        MessageBox.Show("\n\n".join(summary + ["Report saved to " + str(destination)]), "Access Review")
    return [[name, count["score_pct"], count["Pass"], count["Fail"], count["Unable to verify"], count["total"]]
            for name, count in report["score"].items()] + [
                [[row["check"], row["location"], row["result"], row["action"]]
                 for rows in report["profiles"].values() for row in rows if row["result"] != "Pass"],
                list(report.get("views", {})), report.get("view_error", ""), str(destination), report["issue_schedule"],
                report.get("revit_issue_schedule", report.get("revit_issue_schedule_error", ""))]
