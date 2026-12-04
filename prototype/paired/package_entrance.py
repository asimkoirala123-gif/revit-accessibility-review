"""Package the manual entrance screen and local Revit verification runners."""

import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from package_graph import workspace, write_graph

HOST = '''
clr.AddReference("RevitServices")
from RevitServices.Persistence import DocumentManager
host = DocumentManager.Instance
doc = host.CurrentDBDocument
app = host.CurrentUIApplication.Application
'''
ENTRY = '''
names = ("Entrance_Baseline.rvt", "Entrance_Barriers.rvt")
if doc is None or os.path.basename(doc.PathName) not in names:
    OUT = ["Open either saved entrance test model with the companion RVT beside it."]
else:
    settings = entrance_dialog() if IN[0] else DEFAULTS.copy()
    if settings is None:
        OUT = ["Cancelled."]
    else:
        directory = os.path.dirname(doc.PathName)
        target = next(name for name in names if name != os.path.basename(doc.PathName))
        companion = next((item for item in app.Documents if item.PathName == os.path.join(directory, target)), None)
        opened_here = companion is None
        companion = app.OpenDocumentFile(os.path.join(directory, target)) if opened_here else companion
        try:
            OUT = []
            for model in sorted((doc, companion), key=lambda item: 0 if os.path.basename(item.PathName) == names[0] else 1):
                report = entrance_report(model, settings)
                files = export_entrance(report, os.path.join(directory, "entrance-reports"))
                OUT.append([report["model"], [
                    [row["check"], row["result"], None if row["measured"] is None else round(row["measured"], 3),
                     row["limit"], row["unit"]]
                    for row in report["findings"]], files])
        finally:
            if opened_here:
                companion.Close(False)
'''

code = (HERE / "entrance_screen.py").read_text(encoding="utf-8") + HOST + ENTRY
screen = "SCREEN_HASH = {!r}\n".format(sha256(code.encode()).hexdigest()) + code
graph = workspace(screen, "Paired entrance accessibility screen",
                  "Read ramp and door geometry from the two saved entrance mock-ups.", refresh_input=True)
graph["Nodes"][0]["InputValue"] = True
graph["Nodes"][0]["Description"] = "Show the editable draft NBC comparison values."
graph["View"]["NodeViews"][0]["Name"] = "Show parameter popup"
write_graph(HERE / "Paired_Entrance_Screen.dyn", graph)

if len(sys.argv) > 1:
    stage = Path(sys.argv[1])
    stage.mkdir(parents=True, exist_ok=True)
    write_graph(stage / "Paired_Entrance_Screen.dyn", graph)
    folder = (HERE.parents[1] / "models/paired").as_posix()
    fixture = (HERE / "entrance_fixture.py").read_text(encoding="utf-8")
    imports = '\nimport clr\nimport os\nclr.AddReference("RevitAPI")\nfrom Autodesk.Revit import DB\nAPP_ID = "UD.Paired.Entrance"\n'
    run = """
try:
    OUT = create_entrance_pair(app, %r)
except Exception:
    import traceback
    with open(os.path.join(%r, "entrance-prepare-error.txt"), "w", encoding="utf-8") as stream:
        stream.write(traceback.format_exc())
    raise
""" % (folder, folder)
    write_graph(stage / "Prepare_Entrance.dyn", workspace(imports + HOST + fixture + run,
                "Prepare entrance pair", "Save two copies with matched experimental geometry."))

    witness_path = HERE / "entrance_witness.py"
    if witness_path.exists():
        witness = witness_path.read_text(encoding="utf-8")
        witness_scope = '\nWITNESS_MODELS = ("Entrance_Baseline.rvt", "Entrance_Barriers.rvt")\nWITNESS_REPORT_FOLDER = "entrance-reports"\n'
        write_graph(stage / "Verify_Entrance_Faces.dyn", workspace(imports + HOST + witness_scope + witness,
                    "Verify entrance faces", "Measure saved faces by plane positions, edge length and angle."))
