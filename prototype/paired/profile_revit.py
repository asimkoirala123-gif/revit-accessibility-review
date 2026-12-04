"""Dynamo entry point for the selected jurisdiction and graphical report."""

def selection_dialog():
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Drawing import Point, Size
    from System.Windows.Forms import (Button, ComboBox, ComboBoxStyle, DialogResult, Form,
                                      FormStartPosition, Label)

    window = Form()
    window.Text = "Entrance accessibility profiles"
    window.ClientSize = Size(512, 192)
    window.StartPosition = FormStartPosition.CenterScreen
    window.TopMost = True
    label = Label()
    label.Text = ("Reference profile\nSelect the jurisdiction or compare both profiles side by side.\n"
                  "Scores cover the five measured dimensions.")
    label.Location, label.Size = Point(16, 15), Size(475, 64)
    dropdown = ComboBox()
    dropdown.DropDownStyle = ComboBoxStyle.DropDownList
    dropdown.Location, dropdown.Size = Point(16, 84), Size(478, 26)
    keys = ("nepal", "usa", "compare")
    for key in keys:
        dropdown.Items.Add(CHOICES[key])
    dropdown.SelectedIndex = 0
    run = Button()
    run.Text, run.DialogResult = "Run and save reports", DialogResult.OK
    run.Location, run.Size = Point(265, 141), Size(143, 29)
    cancel = Button()
    cancel.Text, cancel.DialogResult = "Cancel", DialogResult.Cancel
    cancel.Location, cancel.Size = Point(415, 141), Size(79, 29)
    for control in (label, dropdown, run, cancel):
        window.Controls.Add(control)
    window.AcceptButton, window.CancelButton = run, cancel
    try:
        if window.ShowDialog() == DialogResult.OK:
            return keys[dropdown.SelectedIndex]
    finally:
        window.Dispose()


def vertical_sill(model):
    sill = tagged_objects(model).get("sill")
    if sill is None:
        return False
    solids = [solid for solid in sill.get_Geometry(DB.Options()) if
              isinstance(solid, DB.Solid) and solid.Volume > 0]
    return len(solids) == 1 and solids[0].Faces.Size == 6 and all(
        isinstance(face, DB.PlanarFace) and
        max(abs(face.FaceNormal.X), abs(face.FaceNormal.Y), abs(face.FaceNormal.Z)) > 0.999999
        for face in solids[0].Faces)


def profile_report(model, selected):
    measured = entrance_report(model, DEFAULTS)
    data = {key: measured[key] for key in ("model", "saved_rvt_sha256", "embedded_graph_source_sha256",
                                         "revit", "run_utc", "model_modified", "evidence",
                                         "ramp_rise_mm", "ramp_run_mm")}
    square = vertical_sill(model)
    selected_profiles = ("nepal", "usa") if selected == "compare" else (selected,)
    data.update({
        "selection": selected, "vertical_sill": square,
        "profiles": [measure_profile(measured, name, square) for name in selected_profiles],
        "scope": ("Five dimensional checks on a tagged entrance mock-up. The door is a shallow manual "
                  "swinging opening at 90°. Ramp width is deck width. Handrail clearance, the full route "
                  "and other access requirements are listed for manual review.")
    })
    return data


def export_profiles(data, folder):
    os.makedirs(folder, exist_ok=True)
    basename = os.path.splitext(data["model"])[0]
    base = os.path.join(folder, basename + "_" + data["selection"])
    with open(base + ".json", "w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
    with open(base + ".html", "w", encoding="utf-8") as stream:
        stream.write(graphical_report(data))
    columns = ("profile", "check", "result", "measured", "limit", "unit", "clause", "element_ids", "action")
    with open(base + ".csv", "w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, columns, extrasaction="ignore")
        writer.writeheader()
        for profile in data["profiles"]:
            for row in profile["findings"]:
                writer.writerow(dict(row, profile=profile["id"], element_ids=" ".join(row["element_ids"])))
    return [base + suffix for suffix in (".html", ".json", ".csv")]


def run_profiles(active, application, selection):
    pairs = (("Entrance_Profile_Baseline.rvt", "Entrance_Profile_Barriers.rvt"),
             ("Entrance_Baseline.rvt", "Entrance_Barriers.rvt"))
    active_name = os.path.basename(active.PathName)
    directory = os.path.dirname(active.PathName)
    if not tagged_objects(active):
        raise ValueError("The saved model contains no uniquely tagged entrance fixture elements.")
    names = next((pair for pair in pairs if active_name in pair and
                  all(os.path.isfile(os.path.join(directory, name)) for name in pair)), (active_name,))
    output = []
    for name in names:
        target = os.path.join(directory, name)
        already_open = next((item for item in application.Documents if
                             os.path.normcase(item.PathName) == os.path.normcase(target)), None)
        model = already_open or application.OpenDocumentFile(target)
        try:
            data = profile_report(model, selection)
            files = export_profiles(data, os.path.join(directory, "profile-reports"))
            output.append([name, [[item["name"], item["score_pct"], item["status"]]
                                  for item in data["profiles"]], files])
        finally:
            if already_open is None:
                model.Close(False)
    return output
