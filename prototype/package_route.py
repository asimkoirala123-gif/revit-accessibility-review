"""Generate the standalone Dynamo workspace for the route audit."""

import sys
from hashlib import sha256
from pathlib import Path

from package_graph import workspace, write_graph

HERE = Path(__file__).resolve().parent
SOURCES = ("layout.py", "geometry.py", "revit_screen.py", "route_search.py", "route_revit.py")
ENTRY = '''
clr.AddReference("RevitServices")
from RevitServices.Persistence import DocumentManager
model = DocumentManager.Instance.CurrentDBDocument
OUT = write_route_audit(model) if model and model.PathName else ["Open the saved health-post RVT."]
'''
code = "\n\n".join((HERE / name).read_text(encoding="utf-8") for name in SOURCES) + ENTRY
graph = workspace("SOURCE_HASH = {!r}\n".format(sha256(code.encode()).hexdigest()) + code,
                  "Kathmandu route audit", "Find clearance paths and a WC turning space.")
filename = "Kathmandu_Route_Audit.dyn"
write_graph(HERE / filename, graph)
if len(sys.argv) > 1:
    stage = Path(sys.argv[1])
    stage.mkdir(parents=True, exist_ok=True)
    write_graph(stage / filename, graph)
