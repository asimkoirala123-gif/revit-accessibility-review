"""Generate the enhanced review graph without changing the historical checker."""

import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from package_graph import workspace, write_graph

ENTRY = '''
clr.AddReference("RevitServices")
from RevitServices.Persistence import DocumentManager
host = DocumentManager.Instance
OUT = run_review(host.CurrentDBDocument, host.CurrentUIApplication, bool(IN[0]))
'''
SOURCES = ("entrance_screen.py", "profile_rules.py", "profile_html.py", "profile_revit.py",
           "review_bundle.py", "review_html.py", "review_revit.py")
code = "\n\n".join((HERE / name).read_text(encoding="utf-8") for name in SOURCES) + ENTRY
graph = workspace("SCREEN_HASH = {!r}\n".format(sha256(code.encode()).hexdigest()) + code,
                  "Paired entrance review", "Review, locate and preserve entrance findings.", refresh_input=True)
graph["Nodes"][0]["InputValue"] = True
graph["View"]["NodeViews"][0]["Name"] = "Show setup and results dialogs"
filename = "Paired_Entrance_Review.dyn"
write_graph(HERE / filename, graph)
if len(sys.argv) > 1:
    stage = Path(sys.argv[1])
    stage.mkdir(parents=True, exist_ok=True)
    write_graph(stage / filename, graph)
