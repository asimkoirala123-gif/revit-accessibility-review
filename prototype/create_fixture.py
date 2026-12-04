"""Generate a fresh synthetic RVT from the stock Revit 2026 metric template.

Run inside Revit with pyRevit's script runner. This script uses no open model.
"""

import json
import os
import sys
import traceback

import clr
clr.AddReference("RevitAPI")
from Autodesk.Revit import DB
from System.Collections.Generic import List

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUTPUT = os.path.join(ROOT, "models", "Kathmandu_Health_Post.rvt")
RAW = os.path.join(ROOT, "results", "raw")
REPORT = os.path.join(RAW, "prototype-revit-report.json")
LOG = os.path.join(RAW, "prototype-create-fixture.log")

sys.path.insert(0, HERE)
from layout import MARK, WALL_MM, WALL_HEIGHT_MM, LABELS, fixture_walls, fixture_solids


def mm(value):
    return DB.UnitUtils.ConvertToInternalUnits(value, DB.UnitTypeId.Millimeters)


def xyz(x, y, z=0):
    return DB.XYZ(mm(x), mm(y), mm(z))


def rectangle(bounds):
    x0, y0, x1, y1 = bounds
    points = [xyz(x0, y0), xyz(x1, y0), xyz(x1, y1), xyz(x0, y1)]
    loop = DB.CurveLoop()
    for index, point in enumerate(points):
        loop.Append(DB.Line.CreateBound(point, points[(index + 1) % len(points)]))
    loops = List[DB.CurveLoop]()
    loops.Add(loop)
    return loops


def material(doc, name, rgb):
    mat_id = DB.Material.Create(doc, name)
    mat = doc.GetElement(mat_id)
    mat.Color = DB.Color(*rgb)
    return mat_id


def populate(doc):
    level = min(DB.FilteredElementCollector(doc).OfClass(DB.Level),
                key=lambda item: abs(item.ProjectElevation))
    if abs(level.ProjectElevation) > mm(0.01):
        raise RuntimeError("Expected a template level at the model origin.")

    wall_type = next(item for item in DB.FilteredElementCollector(doc).OfClass(DB.WallType)
                     if item.Kind == DB.WallKind.Basic)
    fixture_wall_type = wall_type.Duplicate("UD fixture - 150 mm")
    layers = List[DB.CompoundStructureLayer]()
    wall_mat = material(doc, "UD fixture walls", (204, 209, 218))
    layers.Add(DB.CompoundStructureLayer(mm(WALL_MM), DB.MaterialFunctionAssignment.Structure, wall_mat))
    fixture_wall_type.SetCompoundStructure(DB.CompoundStructure.CreateSimpleCompoundStructure(layers))

    for name, (x0, y0, x1, y1) in sorted(fixture_walls().items()):
        wall = DB.Wall.Create(doc, DB.Line.CreateBound(xyz(x0, y0), xyz(x1, y1)),
                              fixture_wall_type.Id, level.Id, mm(WALL_HEIGHT_MM), 0, False, False)
        for end in (0, 1):
            DB.WallUtils.DisallowWallJoinAtEnd(wall, end)
        wall.get_Parameter(DB.BuiltInParameter.ALL_MODEL_MARK).Set(MARK + name)

    floor_type = next(item for item in DB.FilteredElementCollector(doc).OfClass(DB.FloorType)
                      if not item.IsFoundationSlab)
    slab = DB.Floor.Create(doc, rectangle((0, 0, 12000, 10000)), floor_type.Id, level.Id)
    slab.get_Parameter(DB.BuiltInParameter.ALL_MODEL_MARK).Set(MARK + "slab")

    door_mat = material(doc, "UD demonstrated open doors", (55, 110, 154))
    obstacle_mat = material(doc, "UD fixture obstructions", (178, 102, 49))
    for name, (box, height) in sorted(fixture_solids().items()):
        finish = door_mat if "/" in name else obstacle_mat
        options = DB.SolidOptions(finish, DB.ElementId.InvalidElementId)
        shape = DB.GeometryCreationUtilities.CreateExtrusionGeometry(
            rectangle(box), DB.XYZ.BasisZ, mm(height), options)
        geometry = List[DB.GeometryObject]()
        geometry.Add(shape)
        element = DB.DirectShape.CreateElement(doc, DB.ElementId(DB.BuiltInCategory.OST_GenericModel))
        element.ApplicationId = "KathmanduAccessibilityBIMPrototype"
        element.ApplicationDataId = MARK + name
        element.Name = name
        element.SetShape(geometry)

    plan_type = next(item for item in DB.FilteredElementCollector(doc).OfClass(DB.ViewFamilyType)
                     if item.ViewFamily == DB.ViewFamily.FloorPlan)
    plan = DB.ViewPlan.Create(doc, plan_type.Id, level.Id)
    plan.Name = "UD - Accessibility Fixture"
    plan.Scale = 75
    note_type = doc.GetDefaultElementTypeId(DB.ElementTypeGroup.TextNoteType)
    for name, x, y in LABELS:
        DB.TextNote.Create(doc, plan.Id, xyz(x - 1000, y), name, note_type)
    DB.StartingViewSettings.GetStartingViewSettings(doc).ViewId = plan.Id


def new_fixture(application):
    if os.path.exists(OUTPUT):
        raise IOError("The fixture already exists. Preserve or rename it before regenerating.")
    template = os.path.join(os.environ["ProgramData"], "Autodesk", "RVT 2026",
                            "Templates", "Default_M_ENU.rte")
    doc = application.NewProjectDocument(template)
    try:
        transaction = DB.Transaction(doc, "Create Kathmandu accessibility research fixture")
        transaction.Start()
        try:
            populate(doc)
        except Exception:
            transaction.RollBack()
            raise
        if transaction.Commit() != DB.TransactionStatus.Committed:
            raise RuntimeError("Fixture creation transaction did not commit.")

        # Verify the same source that is embedded in the shipped Dynamo node.
        namespace = {}
        for file_name in ("layout.py", "geometry.py", "revit_screen.py"):
            path = os.path.join(HERE, file_name)
            with open(path, "rb") as source:
                exec(compile(source.read(), path, "exec"), namespace)
        payload = namespace["screen_fixture"](doc)
        with open(REPORT, "w") as report:
            json.dump(payload, report, indent=2)
        if (len(payload["findings"]) != 14
            or sum(row["result"] == "Fail" for row in payload["findings"]) != 2
            or sum(row["result"] == "Unable to verify" for row in payload["findings"]) != 1):
            raise RuntimeError("Fixture verification failed. Inspect " + REPORT)

        save = DB.SaveAsOptions()
        save.OverwriteExistingFile = False
        doc.SaveAs(OUTPUT, save)
    finally:
        doc.Close(False)


if not os.path.isdir(RAW):
    os.makedirs(RAW)
try:
    new_fixture(__revit__.Application)
    with open(LOG, "w") as log:
        log.write("Created and verified " + OUTPUT + "\n")
except Exception:
    with open(LOG, "w") as log:
        log.write(traceback.format_exc())
    raise
