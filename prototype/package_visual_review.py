"""Generate the fixture-aware visual review Dynamo graph."""

import json
import sys
from hashlib import sha256
from pathlib import Path

from package_graph import workspace, write_graph

HERE = Path(__file__).resolve().parent
SOURCES = ("layout.py", "geometry.py", "revit_screen.py", "route_search.py", "route_revit.py",
           "paired/entrance_screen.py", "paired/profile_rules.py", "paired/profile_revit.py", "visual_review.py",
           "jurisdictions/rules.py", "jurisdictions/profile_import.py", "jurisdictions/issue_schedule.py",
           "jurisdictions/revit_evidence.py", "jurisdictions/clinic_route.py", "jurisdictions/review.py")
ENTRY = '''
clr.AddReference("RevitServices")
from RevitServices.Persistence import DocumentManager
OUT = run_jurisdiction_review(DocumentManager.Instance.CurrentDBDocument, bool(IN[0]))
'''
profiles = json.loads((HERE / "jurisdictions/profiles.v1.json").read_text(encoding="utf-8-sig"))
source = "PROFILE_DATA = {!r}\n".format(profiles) + "\n\n".join(
    (HERE / name).read_text(encoding="utf-8-sig") for name in SOURCES) + ENTRY
code = "SOURCE_HASH = SCREEN_HASH = {!r}\n".format(sha256(source.encode()).hexdigest()) + source
graph = workspace(code, "Accessibility visual review", "Select a jurisdiction and review door clear openings and ramp running slopes in the active project.",
                  refresh_input=True)
graph["Nodes"][0]["InputValue"] = True
graph["Nodes"][0]["Description"] = "True creates a new 3D and floor-plan view. False writes findings only."
graph["View"]["NodeViews"][0]["Name"] = "Create red review views"
name = "Accessibility_Visual_Review.dyn"
write_graph(HERE / name, graph)
if len(sys.argv) > 1:
    stage = Path(sys.argv[1])
    stage.mkdir(parents=True, exist_ok=True)
    write_graph(stage / name, graph)
