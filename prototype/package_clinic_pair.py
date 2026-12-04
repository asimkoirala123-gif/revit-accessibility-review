"""Generate Revit-hosted runner for the licensed clinic test pair."""
import sys
from pathlib import Path

from package_graph import workspace, write_graph

HERE = Path(__file__).resolve().parent
BENCHMARK = HERE.parent / "models" / "open-benchmark"
STAGING = Path(sys.argv[1]) if len(sys.argv) > 1 else BENCHMARK
HEADER = """
import clr
import json
import traceback
from pathlib import Path

clr.AddReference("RevitAPI")
clr.AddReference("RevitServices")
from Autodesk.Revit import DB
from Autodesk.Revit.DB.IFC import IFCImportOptions
from RevitServices.Persistence import DocumentManager

APP_ID = "UD.Paired.Entrance"
ROOT = Path(%r)
""" % str(BENCHMARK)
BODY = """
def point(x, y, z):
    scale = DB.UnitUtils.ConvertToInternalUnits(1, DB.UnitTypeId.Millimeters)
    return ORIGIN.Add(DB.XYZ(x * scale, y * scale, z * scale))


def prepare_clinic(app):
    global ORIGIN
    source = ROOT / "source" / "Clinic_Architectural.ifc"
    cases = {
        "Clinic_Entrance_Baseline.rvt": (2000, 1200, 1750, 1060, 6),
        "Clinic_Entrance_Barriers.rvt": (900, 940, 1050, 780, 20),
    }
    destinations = {name: ROOT / name for name in cases}
    if any(path.exists() for path in destinations.values()):
        raise ValueError("Clinic output already exists. Preserve the pair before generating again.")
    with IFCImportOptions() as options:
        doc = app.OpenIFCDocument(str(source), options)
    try:
        level = min(DB.FilteredElementCollector(doc).OfClass(DB.Level), key=lambda item: abs(item.ProjectElevation))
        wall_boxes = [wall.get_BoundingBox(None) for wall in
                      DB.FilteredElementCollector(doc).OfCategory(DB.BuiltInCategory.OST_Walls).WhereElementIsNotElementType()]
        wall_boxes = [bounds for bounds in wall_boxes if bounds is not None]
        if not wall_boxes:
            raise ValueError("Clinic import did not yield any wall bounds.")
        ORIGIN = DB.XYZ(min(b.Min.X for b in wall_boxes) - 30,
                        min(b.Min.Y for b in wall_boxes), level.ProjectElevation)
        view_types = list(DB.FilteredElementCollector(doc).OfClass(DB.ViewFamilyType))
        current = {}
        for name, (run, width, landing, open_width, threshold) in cases.items():
            with DB.Transaction(doc, "Place dimensioned accessibility comparison bay") as transaction:
                transaction.Start()
                try:
                    solids = {
                        "ramp": solid_from_profile([point(x, -width / 2, z) for x, z in
                                                    ((-run, -140), (0, -20), (0, 120), (-run, 0))],
                                                   DB.XYZ.BasisY, width),
                        "landing": box(0, landing, -750, 750, -20, 120),
                        "open_leaf": box(landing, landing + 950, -open_width / 2 - 45, -open_width / 2, 120, 2220),
                        "stop": box(landing, landing + 120, open_width / 2, open_width / 2 + 50, 120, 2220),
                        "sill": box(landing, landing + 120, -open_width / 2, open_width / 2, 120, 120 + threshold)
                    }
                    update_parts(doc, solids, current)
                    if len(current) == 5 and name == next(iter(cases)):
                        kind = next(t for t in view_types if t.ViewFamily == DB.ViewFamily.ThreeDimensional)
                        view = DB.View3D.CreateIsometric(doc, kind.Id)
                        view.Name = "UD Clinic - Entrance Test Bay"
                        bounds = DB.BoundingBoxXYZ()
                        bounds.Min, bounds.Max = point(-2750, -1800, -300), point(3500, 1800, 2700)
                        view.SetSectionBox(bounds)
                        view.IsSectionBoxActive = True
                        DB.StartingViewSettings.GetStartingViewSettings(doc).ViewId = view.Id
                    if transaction.Commit() != DB.TransactionStatus.Committed:
                        raise ValueError("Clinic fixture transaction did not commit")
                except Exception:
                    if transaction.GetStatus() == DB.TransactionStatus.Started:
                        transaction.RollBack()
                    raise
            with DB.SaveAsOptions() as options:
                doc.SaveAs(str(destinations[name]), options)
        return {"models": [str(path) for path in destinations.values()], "revit": app.VersionBuild,
                "original": str(source), "test_geometry": "Separate comparison bay with Revit DirectShape solids",
                "design_values": cases, "columns": ["going_mm", "ramp_width_mm", "landing_mm", "door_mm", "threshold_mm"],
                "rise_mm": 120}
    finally:
        doc.Close(False)


try:
    result = prepare_clinic(DocumentManager.Instance.CurrentUIApplication.Application)
    (ROOT / "clinic-preparation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    OUT = result["models"]
except Exception:
    (ROOT / "clinic-preparation-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
    raise
"""
fixture = (HERE / "paired" / "entrance_fixture.py").read_text(encoding="utf-8")
# Reuse solid and DirectShape functions, with clinic-specific positioning and save logic.
fixture = fixture[:fixture.index("\ndef create_entrance_pair")]
graph = workspace(HEADER + fixture + BODY, "Prepare clinic RVT pair",
                  "Import the licensed clinic IFC and save two controlled entrance test models.")
STAGING.mkdir(parents=True, exist_ok=True)
write_graph(STAGING / "Prepare_Clinic_Entrance_Pair.dyn", graph)
