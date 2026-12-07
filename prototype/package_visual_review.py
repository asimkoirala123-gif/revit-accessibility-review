"""Package the shared review source for the Revit command and Dynamo graph."""

import json
import sys
from base64 import b64encode
from hashlib import sha256
from pathlib import Path

from package_graph import workspace, write_graph

HERE = Path(__file__).resolve().parent
SOURCES = ("layout.py", "geometry.py", "revit_screen.py", "route_search.py", "route_revit.py",
           "paired/entrance_screen.py", "paired/profile_rules.py", "paired/profile_revit.py", "visual_review.py",
           "jurisdictions/rules.py", "jurisdictions/profile_import.py", "jurisdictions/issue_schedule.py",
           "jurisdictions/revit_evidence.py", "jurisdictions/clinic_route.py", "jurisdictions/review_ui.py", "jurisdictions/review.py")
ENTRY = '''
clr.AddReference("RevitServices")
from RevitServices.Persistence import DocumentManager
OUT = run_jurisdiction_review(DocumentManager.Instance.CurrentDBDocument, bool(IN[0]))
'''
profiles = json.loads((HERE / "jurisdictions/profiles.v1.json").read_text(encoding="utf-8-sig"))
logo = (HERE.parent / "add-in/Assets/AccessAbility.Mark.png").read_bytes()
source = "PROFILE_DATA = {!r}\nREVIEW_LOGO_PNG = {!r}\n".format(profiles, b64encode(logo).decode("ascii")) + "\n\n".join(
    (HERE / name).read_text(encoding="utf-8-sig") for name in SOURCES)


def packaged_source(source):
    return "SOURCE_HASH = SCREEN_HASH = {!r}\n".format(sha256(source.encode()).hexdigest()) + source


if sys.argv[1:2] == ["--script"]:
    Path(sys.argv[2]).write_text(packaged_source(source), encoding="utf-8", newline="\n")
else:
    graph = workspace(packaged_source(source + ENTRY), "Accessibility visual review",
                      "Select a jurisdiction and review door clear openings and ramp running slopes in the active project.",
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
