"""Package the jurisdiction screen and optional fixture and witness runners."""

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
if doc is None or not doc.PathName:
    OUT = ["Open a saved entrance baseline or barrier RVT."]
else:
    selection = selection_dialog() if IN[0] else "compare"
    OUT = run_profiles(doc, app, selection) if selection else ["Cancelled."]
'''
names = ("Entrance_Profile_Baseline.rvt", "Entrance_Profile_Barriers.rvt")
sources = ("entrance_screen.py", "profile_rules.py", "profile_html.py", "profile_revit.py")
code = "\n\n".join((HERE / file).read_text(encoding="utf-8") for file in sources) + HOST + ENTRY
screen = "SCREEN_HASH = {!r}\n".format(sha256(code.encode()).hexdigest()) + code
graph = workspace(screen, "Entrance jurisdiction screen", "Compare source-linked entrance dimensions.", refresh_input=True)
graph["Nodes"][0]["InputValue"] = True
graph["View"]["NodeViews"][0]["Name"] = "Show jurisdiction dropdown"
write_graph(HERE / "Paired_Entrance_Profiles.dyn", graph)

if len(sys.argv) > 1:
    stage = Path(sys.argv[1])
    stage.mkdir(parents=True, exist_ok=True)
    write_graph(stage / "Paired_Entrance_Profiles.dyn", graph)
    folder = (HERE.parents[1] / "models/paired").as_posix()
    imports = '\nimport clr\nimport os\nclr.AddReference("RevitAPI")\nfrom Autodesk.Revit import DB\nAPP_ID = "UD.Paired.Entrance"\n'
    fixture = (HERE / "entrance_fixture.py").read_text(encoding="utf-8")
    run = """
try:
    OUT = create_entrance_pair(app, %r, %r, ((7200, 1100, 1650, 960, 6), (5400, 960, 1350, 850, 10)))
except Exception:
    import traceback
    with open(os.path.join(%r, "profile-prepare-error.txt"), "w", encoding="utf-8") as stream:
        stream.write(traceback.format_exc())
    raise
""" % (folder, names, folder)
    write_graph(stage / "Prepare_Profile_Pair.dyn", workspace(imports + HOST + fixture + run,
                "Prepare profile pair", "Create matched entrance models with profile-dependent findings."))
    witness = (HERE / "entrance_witness.py").read_text(encoding="utf-8")
    scope = '\nWITNESS_MODELS = {!r}\nWITNESS_REPORT_FOLDER = "profile-reports"\n'.format(names)
    write_graph(stage / "Verify_Profile_Pair.dyn", workspace(imports + HOST + scope + witness,
                "Verify profile pair", "Measure both fixtures independently by Revit face planes and edges."))
