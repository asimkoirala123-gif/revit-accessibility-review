"""Review preflight, run handling and active-document navigation."""

def companion_for(name):
    pairs = (("Entrance_Profile_Baseline.rvt", "Entrance_Profile_Barriers.rvt"),
             ("Entrance_Baseline.rvt", "Entrance_Barriers.rvt"))
    return next((other for pair in pairs if name in pair for other in pair if other != name), None)


def review_dialog(model, companion, default_root):
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Drawing import Point, Size
    from System.Windows.Forms import (Button, CheckBox, ComboBox, ComboBoxStyle, DialogResult, FolderBrowserDialog,
                                      Form, FormBorderStyle, FormStartPosition, Label, TextBox)

    form = Form()
    form.Text = "Entrance review setup"
    form.ClientSize = Size(575, 284)
    form.FormBorderStyle = FormBorderStyle.FixedDialog
    form.StartPosition = FormStartPosition.CenterScreen
    form.TopMost = True
    form.MaximizeBox = False
    form.MinimizeBox = False

    def place(control, x, y, width, height):
        control.Location, control.Size = Point(x, y), Size(width, height)
        form.Controls.Add(control)
        return control

    active = os.path.basename(model.PathName)
    title = Label()
    title.Text = "Active model: " + active
    place(title, 16, 12, 540, 23)
    hint = Label()
    hint.Text = "The report records live geometry and the checksum of the saved RVT."
    place(hint, 16, 39, 540, 23)
    label = Label()
    label.Text = "Reference profile"
    place(label, 16, 72, 540, 20)
    profiles = place(ComboBox(), 16, 94, 541, 26)
    profiles.AccessibleName, profiles.DropDownStyle = "Reference profile", ComboBoxStyle.DropDownList
    keys = ("nepal", "usa", "compare")
    for key in keys:
        profiles.Items.Add(CHOICES[key])
    profiles.SelectedIndex = 0
    scope = place(CheckBox(), 16, 128, 541, 24)
    present = bool(companion and os.path.isfile(os.path.join(os.path.dirname(model.PathName), companion)))
    scope.Text = ("Include companion: " + companion + ("" if present else " (missing)")
                  if companion else "No named companion for this model")
    scope.Enabled, scope.Checked = companion is not None, present
    folder_label = Label()
    folder_label.Text = "Report folder"
    place(folder_label, 16, 163, 541, 22)
    folder = place(TextBox(), 16, 186, 441, 25)
    folder.AccessibleName, folder.Text = "Report folder", default_root
    browse = place(Button(), 465, 183, 92, 27)
    browse.Text = "Browse…"

    def choose_folder(sender, event):
        picker = FolderBrowserDialog()
        picker.SelectedPath = folder.Text
        try:
            if picker.ShowDialog(form) == DialogResult.OK:
                folder.Text = picker.SelectedPath
        finally:
            picker.Dispose()

    browse.Click += choose_folder
    run = place(Button(), 342, 232, 120, 32)
    run.Text, run.DialogResult = "Run review", DialogResult.OK
    cancel = place(Button(), 470, 232, 87, 32)
    cancel.Text, cancel.DialogResult = "Cancel", DialogResult.Cancel
    form.AcceptButton, form.CancelButton = run, cancel
    form.ActiveControl = profiles
    try:
        if form.ShowDialog() == DialogResult.OK:
            return keys[profiles.SelectedIndex], scope.Checked, folder.Text.strip()
    finally:
        form.Dispose()


def review_results(destination, manifest, reports, active):
    from System.Drawing import Point, Size
    from System.Windows.Forms import (Button, DialogResult, Form, FormBorderStyle, FormStartPosition, Label,
                                      ListBox, TextBox)

    form = Form()
    form.Text = "Entrance review results"
    form.ClientSize = Size(575, 333)
    form.FormBorderStyle = FormBorderStyle.FixedDialog
    form.StartPosition = FormStartPosition.CenterScreen
    form.TopMost = True
    form.MaximizeBox = False
    form.MinimizeBox = False

    def place(control, x, y, width, height):
        control.Location, control.Size = Point(x, y), Size(width, height)
        form.Controls.Add(control)
        return control

    title = place(Label(), 16, 12, 541, 40)
    title.Text = "{} · {}/{} models reported\nSelect an item to see the required action.".format(
        manifest["status"], len(reports), len(manifest["models"]))
    issues = place(ListBox(), 16, 57, 541, 114)
    issues.AccessibleName = "Model errors and accessibility findings"
    items = []
    for model in manifest["models"]:
        name = model["model"]
        if model["status"] == "Failed":
            items.append(("Model error · " + name, model["stage"] + ": " + model["error"], []))
            continue
        report = reports[name]
        for profile in report["profiles"]:
            for row in profile["findings"]:
                if row["result"] == "Pass":
                    continue
                label = "{} · {} · {}".format(row["result"], profile["id"].upper(), row["label"])
                uids = [item["unique_id"] for item in report["evidence"].values()
                        if item and item["element_id"] in row["element_ids"]] if name == active else []
                detail = name + "\r\n" + row["action"]
                if name != active:
                    detail += "\r\nOpen this model in Revit to select its elements."
                items.append((label, detail, uids))
    for title, _, _ in items:
        issues.Items.Add(title)
    details = place(TextBox(), 16, 176, 541, 67)
    details.Multiline, details.ReadOnly = True, True
    details.AccessibleName = "Selected finding details"
    details.Text = "No failed or unresolved dimensions in this run." if not items else ""
    folder_button = place(Button(), 16, 268, 147, 32)
    folder_button.Text = "Open report folder"
    locate = place(Button(), 284, 268, 181, 32)
    locate.Text, locate.DialogResult, locate.Enabled = "Locate in active model", DialogResult.Yes, False
    close = place(Button(), 473, 268, 84, 32)
    close.Text, close.DialogResult = "Close", DialogResult.Cancel

    def show_item(sender, event):
        if issues.SelectedIndex >= 0:
            _, details.Text, uid_list = items[issues.SelectedIndex]
            locate.Enabled = bool(uid_list)

    def open_folder(sender, event):
        try:
            os.startfile(str(destination))
        except OSError as error:
            details.Text = str(destination) + "\r\n" + str(error)

    issues.SelectedIndexChanged += show_item
    folder_button.Click += open_folder
    if items:
        issues.SelectedIndex = 0
    form.CancelButton = close
    try:
        if form.ShowDialog() == DialogResult.Yes and issues.SelectedIndex >= 0:
            return items[issues.SelectedIndex][2]
    finally:
        form.Dispose()


def locate_finding(ui, active, unique_ids):
    from System.Collections.Generic import List

    current = ui.ActiveUIDocument
    if current is None or not current.Document.Equals(active):
        return ["Could not locate: the active model changed."]
    elements = List[DB.ElementId]()
    for uid in unique_ids:
        element = active.GetElement(uid)
        if element is None:
            return ["Could not locate: a reported element is no longer present."]
        elements.Add(element.Id)
    current.Selection.SetElementIds(elements)
    verified = {str(element) for element in current.Selection.GetElementIds()}
    wanted = {str(element) for element in elements}
    if not wanted <= verified:
        return ["Revit did not confirm the selected element IDs."]
    try:
        current.ShowElements(elements)
    except Exception:
        return ["Selected Revit IDs " + ", ".join(sorted(wanted)) + ". Zoom-to-fit was unavailable."]
    return ["Selected Revit IDs " + ", ".join(sorted(wanted)) + "."]


def run_review(active, ui, show_dialog):
    if active is None or not active.PathName or not os.path.isfile(active.PathName):
        return ["Open a saved local entrance RVT. Cloud and unsaved documents need a local test copy."]
    if not tagged_objects(active):
        return ["The active model has no uniquely tagged entrance elements. Open one of the paired entrance RVTs."]
    active_name = os.path.basename(active.PathName)
    directory = os.path.dirname(active.PathName)
    companion = companion_for(active_name)
    output_root = os.path.join(directory, "profile-review-runs")
    include = bool(companion and os.path.isfile(os.path.join(directory, companion)))
    options = review_dialog(active, companion, output_root) if show_dialog else ("compare", include, output_root)
    if options is None:
        return ["Cancelled. No files were written."]
    selection, include_companion, output_root = options
    if not output_root or not os.path.isabs(output_root):
        return ["Choose an absolute local report folder before running the review."]
    targets = [active_name]
    if include_companion and companion:
        targets.append(companion)

    def inspect_model(name):
        if name == active_name:
            return profile_report(active, selection)
        path = os.path.join(directory, name)
        if not os.path.isfile(path):
            raise FileNotFoundError("Companion RVT is missing from the active model's folder.")
        application = ui.Application
        opened = next((item for item in application.Documents if
                       os.path.normcase(item.PathName) == os.path.normcase(path)), None)
        if opened is not None:
            return profile_report(opened, selection)
        model = application.OpenDocumentFile(path)
        try:
            return profile_report(model, selection)
        finally:
            model.Close(False)

    def export_review(data, folder):
        files = export_profiles(data, folder)
        Path(files[0]).write_text(review_html(data), encoding="utf-8")
        return files

    try:
        destination, manifest, reports = write_review_run(output_root, selection, targets, inspect_model,
                                                          export_review, SCREEN_HASH)
    except OSError as error:
        return ["Report folder could not be written. Choose a writable local folder.", str(error)]
    result = [manifest["status"], str(destination / "index.html"), str(destination / "manifest.json"),
              [[row["model"], row["status"], row.get("error", "")] for row in manifest["models"]]]
    if show_dialog:
        uids = review_results(destination, manifest, reports, active_name)
        if uids:
            try:
                result += locate_finding(ui, active, uids)
            except Exception as error:
                result.append("Revit could not select the reported elements. " + str(error))
    return result
