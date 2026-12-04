"""Write the paired-model Dynamo graph and optionally a local fixture runner."""
import os
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from package_graph import workspace, write_graph

SCREEN = (HERE / "screen.py").read_text(encoding="utf-8")
HOST = '''
clr.AddReference("RevitServices")
from RevitServices.Persistence import DocumentManager
app = DocumentManager.Instance.CurrentUIApplication.Application
'''
ENTRY = '''
doc = DocumentManager.Instance.CurrentDBDocument
if doc is None or os.path.basename(doc.PathName) not in ("Passage_Baseline.rvt", "Passage_Obstructed.rvt"):
    OUT = ["Open Passage_Baseline.rvt or Passage_Obstructed.rvt beside pair-scope.json."]
else:
    folder = os.path.dirname(doc.PathName)
    with open(os.path.join(folder, "pair-scope.json"), encoding="utf-8") as stream:
        scope = json.load(stream)
    minimum = settings_dialog(scope) if IN[0] else DEFAULT_MM
    if minimum is None:
        OUT = ["Cancelled."]
    else:
        data = report(doc, scope, minimum)
        files = export_report(data, os.path.join(folder, "reports"))
        OUT = [data["result"], "Measured minimum: " + str(data["clear_mm"]) + " mm",
               "Comparison minimum: " + str(minimum) + " mm", list(files)]
'''
screen_hash = sha256((SCREEN + HOST + ENTRY).encode("utf-8")).hexdigest()
screen = "SCREEN_HASH = {!r}\n".format(screen_hash) + SCREEN
graph = workspace(screen + HOST + ENTRY, "Paired passage screening",
                  "Check one sampled passage and save JSON/CSV evidence.", refresh_input=True)
graph["Nodes"][0]["InputValue"] = True
graph["View"]["NodeViews"][0]["Name"] = "Show parameter popup"
write_graph(HERE / "Paired_Passage_Screen.dyn", graph)

if len(sys.argv) > 1:
    stage = Path(sys.argv[1])
    stage.mkdir(parents=True, exist_ok=True)
    write_graph(stage / "Paired_Passage_Screen.dyn", graph)
    folder = (HERE.parents[1] / "models/paired").as_posix()
    module = (HERE / "prepare.py").read_text(encoding="utf-8")
    run = """
try:
    OUT = prepare(app, %r)
except Exception:
    import traceback
    with open(os.path.join(%r, "prepare-error.txt"), "w", encoding="utf-8") as out:
        out.write(traceback.format_exc())
    raise
""" % (folder, folder)
    write_graph(stage / "Prepare_Pair.dyn", workspace(screen + HOST + module + run,
                "Prepare pair", "Create two test copies and record the measured difference."))
    witness = (HERE / "witness.py").read_text(encoding="utf-8")
    write_graph(stage / "Verify_Saved_Faces.dyn", workspace(witness, "Verify saved faces",
                "Reopen the baseline and measure saved planar references without casting rays."))
