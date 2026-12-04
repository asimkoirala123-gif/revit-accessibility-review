"""This module is embedded in the authoring graph and runs inside Revit."""
import traceback

REPLACEMENTS = (
    ("entry", ("0otfaO0qPDAhynjJ6DnLXx", "3o5ntlA212uQCF0q6eQsZI"), 287, 31695, 1),
    ("admin", ("1byTDaqS91rBnWJlv$nn54",), -3692.5, 34842, 0),
    ("reception", ("1byTDaqS91rBnWJlv$nm6r",), -3732, 26581.5, 1),
)


def inchless(mm_value):
    return DB.UnitUtils.ConvertToInternalUnits(mm_value, DB.UnitTypeId.Millimeters)


def point(x, y, z):
    return DB.XYZ(inchless(x), inchless(y), inchless(z))


def door_parts(x, y, axis, width, opening):
    center, station = (y, x) if axis else (x, y)
    low, high = center - width / 2, center + width / 2
    outer_low, outer_high = center - opening / 2, center + opening / 2

    def panel(a, b, across_a, across_b, z0=0, z1=2100):
        dims = (across_a, across_b, a, b) if axis else (a, b, across_a, across_b)
        return box(*dims, z0, z1)

    return {
        "leaf": panel(low - 45, low, station - 880, station + 65),
        "stop": panel(high, high + 40, station - 65, station + 65),
        "infill_low": panel(outer_low, low - 45, station - 64, station + 64),
        "infill_high": panel(high + 40, outer_high, station - 64, station + 64),
        "head": panel(outer_low, outer_high, station - 64, station + 64, 2100,
                      2375 if opening == 1800 else 2210),
    }


def source_doors(doc):
    doors = [(e, numeric_bounds(bounding_corners(e, DB.Transform.Identity)))
             for e in DB.FilteredElementCollector(doc).OfCategory(DB.BuiltInCategory.OST_Doors)
             .WhereElementIsNotElementType()]
    matches = {}
    for key, guids, x, y, axis in REPLACEMENTS:
        found = [e for e, b in doors if b and abs(mm(b[0][2])) < 150
                 and abs(mm((b[0][0] + b[1][0]) / 2) - x) < 170
                 and abs(mm((b[0][1] + b[1][1]) / 2) - y) < 200]
        if not found:
            raise ValueError("Could not locate source doorway " + key + " near IFC coordinates.")
        for e in found:
            values = [p.AsString() for p in e.Parameters if p.StorageType == DB.StorageType.String]
            recorded = [v for v in values if v in guids]
            matches.setdefault(key, []).append({"id": str(e.Id), "guid": recorded[0] if recorded else None})
    return matches


def put_part(doc, key, solid):
    element = DB.DirectShape.CreateElement(doc, DB.ElementId(DB.BuiltInCategory.OST_GenericModel))
    element.Name = "Clinic route - " + key
    element.ApplicationId = CLINIC_ROUTE_ID
    element.ApplicationDataId = key
    geometry = List[DB.GeometryObject]()
    geometry.Add(solid)
    element.SetShape(geometry)


def export_view(doc, view, path):
    options = DB.ImageExportOptions()
    options.ExportRange = DB.ExportRange.SetOfViews
    ids = List[DB.ElementId]()
    ids.Add(view.Id)
    options.SetViewsAndSheets(ids)
    options.FilePath = str(path)
    options.HLRandWFViewsFileType = DB.ImageFileType.PNG
    options.ShadowViewsFileType = DB.ImageFileType.PNG
    options.ZoomType = DB.ZoomFitType.FitToPage
    options.PixelSize = 2000
    doc.ExportImage(options)


def model_route(app, source, destination, snapshot_folder, cases, name):
    doc = app.OpenDocumentFile(str(source))
    try:
        original = source_doors(doc)
        with DB.Transaction(doc, "Model in-place clinic benchmark") as t:
            t.Start()
            old = [e.Id for e in DB.FilteredElementCollector(doc).OfClass(DB.DirectShape)
                   if e.ApplicationId == APP_ID]
            for key in original:
                old.extend(DB.ElementId(int(e["id"])) for e in original[key])
            ids = List[DB.ElementId]()
            for identifier in old:
                ids.Add(identifier)
            if ids.Count:
                doc.Delete(ids)
            going, entrance, admin, reception, turn = cases
            for (key, _, x, y, axis), width in zip(REPLACEMENTS, (entrance, admin, reception)):
                for part, solid in door_parts(x, y, axis, width, 1800 if key == "entry" else 1067).items():
                    put_part(doc, key + "/" + part, solid)
            ramp_start = 350 + 1530
            ramp_end = ramp_start + going
            center = 31695
            put_part(doc, "landing", box(320, ramp_start, center - 850, center + 850, -150, 0))
            ramp = solid_from_profile([point(x, center - 630, z) for x, z in
                                       ((ramp_start, -220), (ramp_end, -220), (ramp_end, -150), (ramp_start, 0))],
                                      DB.XYZ.BasisY, 1260)
            put_part(doc, "ramp", ramp)
            put_part(doc, "approach", box(ramp_end, ramp_end + 1650, center - 850, center + 850, -250, -150))
            cx, cy = -2450, 31695
            for side, y0, y1 in (("low", cy - turn / 2 - 295, cy - turn / 2),
                                 ("high", cy + turn / 2, cy + turn / 2 + 295)):
                put_part(doc, "turn/" + side, box(cx - 950, cx + 950, y0, y1, 0, 850))
            t.Commit()
        with DB.SaveAsOptions() as options:
            doc.SaveAs(str(destination), options)
        settings = {"profile_id": "us-doj-ada-2010-r1", "edition": "2010 ADA Standards for Accessible Design",
                    "building_use": "health_post", "work_type": "new"}
        # Run the shipping checker. Passing cases also get dedicated portfolio views at the same stations.
        run_jurisdiction_review(doc, True, settings)
        run_file = max((destination.parent / "visual-review-runs").glob("jurisdiction-*.json"),
                       key=lambda p: p.stat().st_mtime_ns)
        run = json.loads(run_file.read_text(encoding="utf-8"))
        selected = [row for row in run["findings"] if row["key"].startswith("clinic/")]
        expected = "Fail" if name == "Before" else "Pass"
        if len(selected) != 5 or any(row["result"] != expected for row in selected):
            raise ValueError("Unexpected geometry outcomes: " + json.dumps(selected))
        if run.get("view_error") or run.get("revit_issue_schedule_error"):
            raise ValueError(str(run.get("view_error") or run.get("revit_issue_schedule_error")))
        if name == "After":
            views = jurisdiction_views(doc, selected, show_pass=True)
        else:
            views = run["views"]
        for view_name, entry in views.items():
            view = doc.GetElement(DB.ElementId(int(entry["id"])))
            key = "Floor" if "3D" in view_name else "Plan"
            # The underlying crop follows identical witness stations; give the comparison identical extents.
            if key == "Plan":
                with DB.Transaction(doc, "Set portfolio plan frame") as t:
                    t.Start()
                    fixed = [{"bounds_internal": [[inchless(-6200), inchless(24500), 0],
                                                 [inchless(6300), inchless(37000), 0]]}]
                    crop_jurisdiction_plan(view, fixed, 0.0)
                    t.Commit()
            export_view(doc, view, snapshot_folder / (name + "-" + key))
        doc.Save()
        return {"model": str(destination), "report": str(run_file), "findings": selected,
                "replaced_source_doors": original, "views": views}
    finally:
        doc.Close(False)


def prepare_main_route(doc):
    if not doc or doc.Title != "Clinic_Entrance_Baseline":
        raise ValueError("Open the saved Clinic_Entrance_Baseline.rvt before running.")
    root = Path(doc.PathName).parent / "Main Route"
    root.mkdir(exist_ok=True)
    screenshots = root / "Revit Exports"
    screenshots.mkdir(exist_ok=True)
    source = root / "Clinic_Source_Working_Copy.rvt"
    cases = {"Before": (1125, 740, 740, 710, 1180), "After": (2250, 1060, 930, 920, 1700)}
    import shutil
    targets = {name: root / ("Clinic_Main_Route_" + name + ".rvt") for name in cases}
    if any(path.exists() for path in targets.values()):
        raise ValueError("Preserve the previously created results before rerunning.")
    shutil.copyfile(doc.PathName, source)
    result = {name: model_route(doc.Application, source, targets[name], screenshots, values, name)
              for name, values in cases.items()}
    (root / "comparison.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return list(targets.values())


try:
    current = DocumentManager.Instance.CurrentDBDocument
    OUT = [str(path) for path in prepare_main_route(current)]
except Exception:
    if current and current.PathName:
        root = Path(current.PathName).parent / "Main Route"
        root.mkdir(exist_ok=True)
        (root / "preparation-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
    raise
