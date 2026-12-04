"""Embed the standalone CPython node into a Dynamo 3.6 manual workspace."""

import json
from hashlib import sha256
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

HERE = Path(__file__).resolve().parent
GRAPH = HERE / "Kathmandu_Accessibility_Screen.dyn"
SOURCES = ("layout.py", "geometry.py", "revit_screen.py")
ENTRY = '''
import json
import sys
from datetime import datetime
clr.AddReference("RevitServices")
from RevitServices.Persistence import DocumentManager

doc = DocumentManager.Instance.CurrentDBDocument
if doc is None:
    OUT = ["Open the Kathmandu_Health_Post.rvt fixture in Revit."]
else:
    refresh = IN[0]
    modified_before = doc.IsModified
    report = screen_fixture(doc)
    report.update({
        "run_utc": datetime.utcnow().isoformat() + "Z",
        "refresh": bool(refresh),
        "python": sys.version.split()[0],
        "embedded_source_sha256": SOURCE_HASH,
        "document_modified_before": modified_before,
        "document_modified_after": doc.IsModified,
    })
    findings = report["findings"]
    counts = {status: sum(row["result"] == status for row in findings)
              for status in ("Pass", "Fail", "Unable to verify")}
    OUT = [
        "{} Pass | {} Fail | {} Unable to verify".format(
            counts["Pass"], counts["Fail"], counts["Unable to verify"]),
        report["disclaimer"],
        "Run UTC: " + report["run_utc"],
        [[row["check"], row["location"], row["result"],
          "Measured: {} mm".format(round(row["measured_mm"], 2)) if row["measured_mm"] is not None else "",
          "Screening minimum: {} mm".format(row["screening_minimum_mm"]) if row["screening_minimum_mm"] is not None else "",
          row["note"]] for row in findings],
        json.dumps(report, indent=2),
    ]
'''


def ident(name):
    return uuid5(NAMESPACE_URL, "Kathmandu Accessibility Prototype/" + name).hex


def port(name, label):
    return {"Id": ident(name), "Name": label, "Description": label,
            "UsingDefaultValue": False, "Level": 2, "UseLevels": False,
            "KeepListStructure": False}


def node_view(node, name, x, y):
    return {"Name": name, "ShowGeometry": False, "Id": node["Id"],
            "IsSetAsInput": False, "IsSetAsOutput": False, "Excluded": False,
            "X": x, "Y": y}


def workspace(code, name, description, refresh_input=False):
    probe = {"ConcreteType": "PythonNodeModels.PythonNode, PythonNodeModels",
             "NodeType": "PythonScriptNode", "Code": code, "Engine": "CPython3",
             "EngineName": "CPython3", "VariableInputPorts": True, "Id": ident(name + "/Python"),
             "Inputs": [], "Outputs": [port(name + "/Python out", "OUT")],
             "Replication": "Disabled", "Description": description}
    watch = {"ConcreteType": "CoreNodeModels.Watch, CoreNodeModels", "NodeType": "ExtensionNode",
             "WatchWidth": 330.0, "WatchHeight": 280.0,
             "Id": ident(name + "/Watch"), "Inputs": [port(name + "/Watch in", "")],
             "Outputs": [port(name + "/Watch out", "")], "Replication": "Disabled",
             "Description": "Displays the report."}
    nodes = [probe, watch]
    views = [node_view(probe, "Read fixture and screen geometry", 100, 170),
             node_view(watch, "Screening results", 455, 170)]
    connectors = [{"Start": probe["Outputs"][0]["Id"], "End": watch["Inputs"][0]["Id"],
                   "Id": ident(name + "/Report connector"), "IsHidden": "False"}]
    if refresh_input:
        toggle = {"ConcreteType": "CoreNodeModels.Input.BoolSelector, CoreNodeModels",
                  "NodeType": "BooleanInputNode", "Id": ident(name + "/Refresh"),
                  "Inputs": [], "Outputs": [port(name + "/Refresh out", "")],
                  "Replication": "Disabled", "InputValue": False,
                  "Description": "Toggle before repeating a run to re-read the model."}
        probe["Inputs"] = [port(name + "/Python in", "IN[0]")]
        nodes.insert(0, toggle)
        views.insert(0, node_view(toggle, "Toggle to refresh", 100, 15))
        connectors.append({"Start": toggle["Outputs"][0]["Id"], "End": probe["Inputs"][0]["Id"],
                           "Id": ident(name + "/Refresh connector"), "IsHidden": "False"})

    return {"Uuid": str(uuid5(NAMESPACE_URL, "Kathmandu Accessibility Prototype/" + name)),
            "IsCustomNode": False, "Description": description, "Name": name,
            "ElementResolver": {"ResolutionMap": {}}, "Inputs": [], "Outputs": [],
            "Nodes": nodes, "Connectors": connectors,
            "Dependencies": [], "NodeLibraryDependencies": [], "Bindings": [],
            "View": {"Dynamo": {"ScaleFactor": 1, "HasRunWithoutCrash": True,
                                "IsVisibleInDynamoLibrary": True, "Version": "3.6.0.9395",
                                "RunType": "Manual", "RunPeriod": "1000"},
                     "NodeViews": views,
                     "Annotations": [], "X": 54.0, "Y": 20.0, "Zoom": 0.85}}


def write_graph(path, graph):
    path.write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    source = "\n\n".join((HERE / name).read_text(encoding="utf-8") for name in SOURCES) + ENTRY
    code = "SOURCE_HASH = {!r}\n".format(sha256(source.encode("utf-8")).hexdigest()) + source
    write_graph(GRAPH, workspace(
        code, "Kathmandu Accessibility Screen",
        "Read-only geometry screening for the supplied Kathmandu health post Revit fixture.",
        refresh_input=True,
    ))
