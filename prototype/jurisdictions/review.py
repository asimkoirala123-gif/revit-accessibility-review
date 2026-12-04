"""Project selector, review views, and reports for jurisdiction profiles."""
import csv


def jurisdiction_dialog(profiles, import_errors=()):
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Drawing import Point, Size
    from System.Windows.Forms import (Button, ComboBox, ComboBoxStyle, DialogResult, Form,
                                      FormStartPosition, Label)
    form = Form()
    form.Text = "Accessibility review"
    form.ClientSize = Size(650, 278)
    form.StartPosition = FormStartPosition.CenterScreen
    form.TopMost = True
    form.MaximizeBox = False
    form.MinimizeBox = False
    options = (
        ("Jurisdiction", [(p["id"], p["jurisdiction"] + (" | " + p["edition"] if p.get("basis_profile_id") else "")) for p in profiles.values()] +
         [("legacy", "Existing fixture review")]),
        ("Edition", []),
        ("Building use", [("unconfirmed", "Select project use"), ("health_post", "Public health post"),
                          ("non_domestic", "Other non-domestic"), ("dwelling", "Dwelling")]),
        ("Work type", [("new", "New construction"), ("alteration", "Existing building / alteration")])
    )
    inputs = {}
    for index, (label, choices) in enumerate(options):
        y = 15 + 42 * index
        name = Label()
        name.Text, name.Location, name.Size = label, Point(16, y + 3), Size(122, 22)
        dropdown = ComboBox()
        dropdown.DropDownStyle = ComboBoxStyle.DropDownList
        dropdown.Location, dropdown.Size = Point(140, y), Size(490, 28)
        for _, display in choices:
            dropdown.Items.Add(display)
        if choices:
            dropdown.SelectedIndex = 0
        form.Controls.Add(name)
        form.Controls.Add(dropdown)
        inputs[label] = dropdown
    note = Label()
    note.Location, note.Size = Point(16, 187), Size(615, 44)
    form.Controls.Add(note)

    def selected_profile():
        return options[0][1][inputs["Jurisdiction"].SelectedIndex][0]

    def display_edition(sender=None, event=None):
        profile = profiles.get(selected_profile())
        edition = inputs["Edition"]
        edition.Items.Clear()
        edition.Items.Add(profile["edition"] if profile else "Existing fixture rules")
        edition.SelectedIndex = 0
        note.Text = ((profile["status"] + " | Confirm scope in the project evidence manifest." +
                      (" {} invalid profile file(s). See the report.".format(len(import_errors)) if import_errors else ""))
                     if profile else "Uses the existing health-post or tagged entrance review.")

    inputs["Jurisdiction"].SelectedIndexChanged += display_edition
    display_edition()
    for text, result, x in (("Run review", DialogResult.OK, 430), ("Cancel", DialogResult.Cancel, 535)):
        button = Button()
        button.Text, button.DialogResult = text, result
        button.Location, button.Size = Point(x, 232), Size(94, 30)
        form.Controls.Add(button)
        if result == DialogResult.OK:
            form.AcceptButton = button
        else:
            form.CancelButton = button
    try:
        if form.ShowDialog() == DialogResult.OK:
            return {"profile_id": selected_profile(), "edition": str(inputs["Edition"].SelectedItem),
                    "building_use": options[2][1][inputs["Building use"].SelectedIndex][0],
                    "work_type": options[3][1][inputs["Work type"].SelectedIndex][0]}
    finally:
        form.Dispose()


def draw_door_clear_width(doc, plan, row, z, highlight):
    """Annotate the recorded projection of the clear opening onto the plan."""
    points = row.get("door_witness_internal_xy")
    if not points or len(points) != 2 or row.get("measured") is None or row.get("limit") is None:
        return []
    a, b = (DB.XYZ(x, y, z) for x, y in points)
    if a.DistanceTo(b) <= doc.Application.ShortCurveTolerance:
        return []
    normal = DB.XYZ.BasisZ.CrossProduct(b.Subtract(a).Normalize())
    tick = normal.Multiply(DB.UnitUtils.ConvertToInternalUnits(50, DB.UnitTypeId.Millimeters))
    segments = [(a, b), (a.Subtract(tick), a.Add(tick)), (b.Subtract(tick), b.Add(tick))]
    ids = []
    for start, end in segments:
        detail = doc.Create.NewDetailCurve(plan, DB.Line.CreateBound(start, end))
        plan.SetElementOverrides(detail.Id, highlight)
        ids.append(str(detail.Id))
    text_type = doc.GetDefaultElementTypeId(DB.ElementTypeGroup.TextNoteType)
    if text_type != DB.ElementId.InvalidElementId:
        middle = a.Add(b).Multiply(0.5)
        right = plan.RightDirection
        clearance = DB.UnitUtils.ConvertToInternalUnits(350, DB.UnitTypeId.Millimeters)
        edge = max(a.DotProduct(right), b.DotProduct(right))
        label_point = middle.Add(right.Multiply(edge - middle.DotProduct(right) + clearance))
        label = DB.TextNote.Create(doc, plan.Id, label_point,
                                   "Clear {:.6g} mm\rMin {:.6g} mm".format(row["measured"], row["limit"]), text_type)
        ids.append(str(label.Id))
    return ids



def full_floor_section(doc, view, level, levels, rows):
    pad = DB.UnitUtils.ConvertToInternalUnits(1000, DB.UnitTypeId.Millimeters)
    elevation = level.ProjectElevation
    upper = next((item.ProjectElevation for item in levels if item.ProjectElevation > elevation + pad), elevation + 4 * pad)
    top = max(upper - pad / 5, max(r["bounds_internal"][1][2] for r in rows) + pad / 5)
    bottom = min(elevation - pad / 2, min(r["bounds_internal"][0][2] for r in rows) - pad / 5)
    horizontal = [row["bounds_internal"] for row in rows]
    categories = (DB.BuiltInCategory.OST_Walls, DB.BuiltInCategory.OST_Floors,
                  DB.BuiltInCategory.OST_Columns, DB.BuiltInCategory.OST_StructuralColumns,
                  DB.BuiltInCategory.OST_RvtLinks)
    failed_links = {row["link_instance_path"][0] for row in rows if row.get("link_instance_path")}
    for category in categories:
        for element in DB.FilteredElementCollector(doc).OfCategory(category).WhereElementIsNotElementType():
            if category == DB.BuiltInCategory.OST_RvtLinks and element.UniqueId not in failed_links:
                continue
            box = element.get_BoundingBox(None)
            if box and box.Min.Z < top and box.Max.Z > bottom:
                horizontal.append(((box.Min.X, box.Min.Y), (box.Max.X, box.Max.Y)))
    section = DB.BoundingBoxXYZ()
    section.Min = DB.XYZ(*(min(box[0][axis] for box in horizontal) - pad for axis in range(2)), bottom)
    section.Max = DB.XYZ(*(max(box[1][axis] for box in horizontal) + pad for axis in range(2)), top)
    view.SetSectionBox(section)
    view.IsSectionBoxActive = True
    for category in (DB.BuiltInCategory.OST_Levels, DB.BuiltInCategory.OST_Grids,
                     DB.BuiltInCategory.OST_VolumeOfInterest, DB.BuiltInCategory.OST_SectionBox):
        identifier = DB.ElementId(category)
        if view.CanCategoryBeHidden(identifier):
            view.SetCategoryHidden(identifier, True)
    return [[point.X, point.Y, point.Z] for point in (section.Min, section.Max)]


def crop_jurisdiction_plan(view, rows, level_z):
    padding = DB.UnitUtils.ConvertToInternalUnits(1500, DB.UnitTypeId.Millimeters)
    low = [min(row["bounds_internal"][0][i] for row in rows) - padding for i in range(2)]
    high = [max(row["bounds_internal"][1][i] for row in rows) + padding for i in range(2)]
    corners = [DB.XYZ(x, y, level_z) for x, y in
               ((low[0], low[1]), (high[0], low[1]), (high[0], high[1]), (low[0], high[1]))]
    crop = DB.CurveLoop()
    for start, end in zip(corners, corners[1:] + corners[:1]):
        crop.Append(DB.Line.CreateBound(start, end))
    view.CropBoxActive = True
    view.CropBoxVisible = False
    view.GetCropRegionShapeManager().SetCropShape(crop)


def jurisdiction_views(doc, rows, show_pass=False):
    """Use local element color and host-space marks for failed linked geometry."""
    targets = [r for r in rows if (r["result"] == "Fail" or (show_pass and r["result"] == "Pass")) and r.get("bounds_internal")]
    if not targets:
        return {}
    types, highlight, fade = view_settings(doc)
    view_type = lambda family: next(t.Id for t in types if t.ViewFamily == family)
    levels = sorted(DB.FilteredElementCollector(doc).OfClass(DB.Level), key=lambda l: l.ProjectElevation)
    if not levels:
        raise ValueError("The host document has no levels for review plans.")
    by_level = {}
    for row in targets:
        z = row.get("plan_elevation_internal")
        if z is None:
            z = row["bounds_internal"][0][2]
        above = [level for level in levels if level.ProjectElevation <= z + 0.1]
        level = above[-1] if above else levels[0]
        by_level.setdefault(level, []).append(row)
    token = "UD Door Ramp " + uuid4().hex[:6]
    with DB.Transaction(doc, "Create door and ramp review views") as transaction:
        transaction.Start()
        try:
            views = []
            floor_sections = {}
            for level, on_level in by_level.items():
                three = DB.View3D.CreateIsometric(doc, view_type(DB.ViewFamily.ThreeDimensional))
                three.Name = token + " - 3D Floor " + str(level.Id)
                three.ViewTemplateId = DB.ElementId.InvalidElementId
                three.DisplayStyle = DB.DisplayStyle.Shading
                floor_sections[three.Name] = full_floor_section(doc, three, level, levels, on_level)
                views.append((three, on_level, None))
                plan = DB.ViewPlan.Create(doc, view_type(DB.ViewFamily.FloorPlan), level.Id)
                plan.Name = token + " - Plan " + str(level.Id)
                plan.ViewTemplateId = DB.ElementId.InvalidElementId
                plan.Scale = 50
                crop_jurisdiction_plan(plan, on_level, level.ProjectElevation)
                views.append((plan, on_level, level.ProjectElevation))
            doc.Regenerate()
            result = {}
            for view, problems, z in views:
                problem_ids = {doc.GetElement(uid).Id for r in problems if r["result"] == "Fail" and not r["link_instance_path"]
                               for uid in r["unique_ids"]}
                elements = DB.FilteredElementCollector(doc, view.Id).WhereElementIsNotElementType().WhereElementIsViewIndependent()
                overridden = []
                for element in elements:
                    if element.Id in problem_ids:
                        view.SetElementOverrides(element.Id, highlight)
                        overridden.append(str(element.Id))
                    elif (element.Category and element.Category.CategoryType == DB.CategoryType.Model
                          and not isinstance(element, (DB.Level, DB.Grid, DB.RevitLinkInstance))
                          and element.get_BoundingBox(None) is not None):
                        view.SetElementOverrides(element.Id, fade)
                markers = {}
                for row in problems:
                    low, high = row["bounds_internal"]
                    pad = DB.UnitUtils.ConvertToInternalUnits(60, DB.UnitTypeId.Millimeters)
                    marker = []
                    if z is not None and row["kind"] == "turning" and row.get("turning_center_internal_xy") and row.get("limit"):
                        cx, cy = row["turning_center_internal_xy"]
                        ink = highlight if row["result"] == "Fail" else DB.OverrideGraphicSettings().SetProjectionLineColor(DB.Color(44, 104, 95))
                        center = DB.XYZ(cx, cy, z)
                        radius = DB.UnitUtils.ConvertToInternalUnits(row["limit"] / 2, DB.UnitTypeId.Millimeters)
                        for first, last in ((0, math.pi), (math.pi, 2 * math.pi)):
                            arc = DB.Arc.Create(center, radius, first, last, DB.XYZ.BasisX, DB.XYZ.BasisY)
                            detail = doc.Create.NewDetailCurve(view, arc)
                            view.SetElementOverrides(detail.Id, ink)
                            marker.append(str(detail.Id))
                    elif z is not None and row["result"] == "Fail":
                        a, b = DB.XYZ(low[0]-pad, low[1]-pad, z), DB.XYZ(high[0]+pad, high[1]+pad, z)
                        points = (a, DB.XYZ(b.X, a.Y, z), b, DB.XYZ(a.X, b.Y, z))
                        for start, end in zip(points, points[1:] + points[:1]):
                            detail = doc.Create.NewDetailCurve(view, DB.Line.CreateBound(start, end))
                            view.SetElementOverrides(detail.Id, highlight)
                            marker.append(str(detail.Id))
                    if z is not None and row["kind"] == "door":
                        marker.extend(draw_door_clear_width(doc, view, row, z, highlight if row["result"] == "Fail" else DB.OverrideGraphicSettings()))
                    markers[row["key"] + "/" + str(row.get("flight", 1))] = marker
                result[view.Name] = {"id": str(view.Id), "markers": markers,
                                     "floor_section_internal": floor_sections.get(view.Name),
                                     "red_host_elements": overridden,
                                     "linked_3d_manual": [r["key"] for r in problems if z is None and r["link_instance_path"]]}
            if transaction.Commit() != DB.TransactionStatus.Committed:
                raise ValueError("Revit did not commit the jurisdiction review views.")
        except Exception:
            if transaction.GetStatus() == DB.TransactionStatus.Started:
                transaction.RollBack()
            raise
    return result


def run_jurisdiction_review(doc, create_views, settings=None):
    if not doc or not doc.PathName or not Path(doc.PathName).is_file():
        return ["Open a saved local Revit project."]
    profiles, import_errors = load_review_profiles(PROFILE_DATA, Path(doc.PathName).parent / "AccessibilityProfiles")
    if settings is None:
        settings = jurisdiction_dialog(profiles, import_errors)
    if settings is None:
        return ["Cancelled."]
    if settings["profile_id"] == "legacy":
        return run_visual_review(doc, create_views)
    profile = profiles[settings["profile_id"]]
    fixture = clinic_route_evidence(doc) or fixture_component_evidence(doc)
    manifest_error = None
    try:
        manifest = context_manifest(doc)
    except (ValueError, OSError, TypeError) as error:
        manifest, manifest_error = {}, str(error)
    native = native_component_evidence(doc, manifest)
    candidates = (fixture or []) + native
    rows = [evaluate_component(profile, settings, evidence) for evidence in candidates]
    digest = hashlib.sha256()
    with Path(doc.PathName).open("rb") as saved_model:
        for chunk in iter(lambda: saved_model.read(1024 * 1024), b""):
            digest.update(chunk)
    report = {"model": doc.PathName, "model_modified": doc.IsModified, "revit": doc.Application.VersionBuild,
              "model_sha256": digest.hexdigest(),
              "embedded_graph_source_sha256": SOURCE_HASH, "settings": settings, "profile": profile,
              "score": component_score(rows), "findings": rows, "fixture_assumptions": fixture is not None,
              "profile_import_errors": import_errors, "project_evidence_error": manifest_error,
              "candidate_counts": {"fixture": len(fixture or []), "project": len(native)},
              "profile_sha256": hashlib.sha256(json.dumps(profile, sort_keys=True).encode("utf-8")).hexdigest(),
              "scope": "Door clear opening, ramp running slope, and designated circular turning pocket where supported. Score = passes / determinate checks. "
                       "Coverage = determinate / applicable-or-uncertain checks. Neither is a building rating."}
    if not rows:
        report["notice"] = "No supported door or ramp candidates were discovered. Confirm modeling and links."
    if create_views and any(row["result"] == "Fail" for row in rows):
        try:
            report["views"] = jurisdiction_views(doc, rows)
        except Exception as error:
            report["view_error"] = "{}: {}".format(type(error).__name__, error)
    if create_views:
        try:
            report["revit_issue_schedule"] = create_revit_issue_schedule(doc, rows)
        except Exception as error:
            report["revit_issue_schedule_error"] = "{}: {}".format(type(error).__name__, error)
    output = Path(doc.PathName).parent / "visual-review-runs"
    output.mkdir(exist_ok=True)
    stem = output / ("jurisdiction-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid4().hex[:6])
    json_path, csv_path = stem.with_suffix(".json"), stem.with_suffix(".csv")
    attach_issue_schedule(report, stem, Path(doc.PathName).name + " / " + profile["edition"], rows)
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    columns = ("kind", "result", "draft_comparison", "measured", "limit", "unit", "location", "key",
               "clause", "source", "profile_id", "profile_status", "action", "evidence_issue")
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows({field: safe_csv_value(row.get(field)) for field in columns} for row in rows)
    return [[settings["edition"], profile["status"], [list(item) for item in report["score"].items()]],
            [[r["kind"], r["location"], r["result"], r["measured"], r["limit"], r["action"]] for r in rows],
            list(report.get("views", {})), report.get("view_error", report.get("notice", "")), str(json_path), str(csv_path), report["issue_schedule"], import_errors,
            report.get("revit_issue_schedule", report.get("revit_issue_schedule_error", ""))]
