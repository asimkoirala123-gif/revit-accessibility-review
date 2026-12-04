"""Revit-hosted generation and verification of the in-place clinic route pair."""
from pathlib import Path
import json
import sys

from package_graph import workspace, write_graph

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / "models" / "open-benchmark"
STAGE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "Main Route"
graph = json.loads((HERE / "Accessibility_Visual_Review.dyn").read_text(encoding="utf-8-sig"))
source = next(node["Code"] for node in graph["Nodes"] if "Code" in node)
source = source[:source.rindex("OUT = run_jurisdiction_review")]
fixture = (HERE / "paired" / "entrance_fixture.py").read_text(encoding="utf-8-sig")
solid_helpers = fixture[fixture.index("def solid_from_profile"):fixture.index("def parts")]
runner = (HERE / "clinic_route_pair.py").read_text(encoding="utf-8-sig")
code = source + "\nfrom System.Collections.Generic import List\n" + solid_helpers + "\n" + runner
compile(code, "clinic route", "exec")
STAGE.mkdir(parents=True, exist_ok=True)
write_graph(STAGE / "Prepare_Clinic_Main_Route.dyn", workspace(
    code, "Prepare clinic main route", "Open Clinic_Entrance_Baseline.rvt and create two new Revit development copies."))
