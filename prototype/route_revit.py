"""Run the route search against the verified Revit health-post fixture."""

import hashlib
import json
import os
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from tempfile import mkdtemp

ROUTE_FLOOR = (0, 0, 12000, 10000)
ROUTE_START = (1200, 5000)
DESTINATIONS = {"Reception": (1900, 8050), "Consultation 1": (5800, 8050),
                "Consultation 2": (9800, 8050), "Accessible WC": (9800, 2250)}
ROUTE_MARGIN_MM = 0.1


def full_box(element):
    options = DB.Options()
    solids = [obj for obj in element.get_Geometry(options) if isinstance(obj, DB.Solid) and obj.Volume > 0]
    if len(solids) != 1 or solids[0].Faces.Size != 6:
        return False
    bounds = element.get_BoundingBox(None)
    size = bounds.Max.Subtract(bounds.Min)
    return (math.isclose(solids[0].Volume, size.X * size.Y * size.Z, rel_tol=1e-6) and
            all(isinstance(face, DB.PlanarFace) and
                max(abs(face.FaceNormal.X), abs(face.FaceNormal.Y), abs(face.FaceNormal.Z)) > 0.9999999
                for face in solids[0].Faces) and
            abs(from_internal(bounds.Min.Z)) <= ROUTE_MARGIN_MM and from_internal(bounds.Max.Z) > 100)


def audit_routes(model):
    saved = Path(model.PathName)
    digest = hashlib.sha256()
    with saved.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            digest.update(chunk)
    report = {"model": saved.name, "saved_sha256": digest.hexdigest(), "graph_source_sha256": SOURCE_HASH,
              "model_modified": model.IsModified, "revit": model.Application.VersionBuild,
              "run_utc": datetime.now(timezone.utc).isoformat(), "margin_mm": ROUTE_MARGIN_MM,
              "route_diameter_mm": ROUTE_SQUARE_MM, "turning_diameter_mm": 1500,
              "start_mm": ROUTE_START, "destinations_mm": DESTINATIONS,
              "scope": "Single interior level from the declared entry point. Disk clearances are research comparisons. "
                       "Site arrival and entry crossing, door operation, toilet transfers, wayfinding and egress require evidence.",
              "manual_review": ["Exterior arrival and continuous approach", "Entry sill and door operation",
                                "Toilet transfer and hardware", "Wayfinding and emergency egress"]}
    try:
        walls, solids, wall_bounds, solid_bounds = collect_fixture(model)
    except ValueError as error:
        report.update(routes={name: {"result": "Unable to verify", "path_mm": None} for name in DESTINATIONS},
                      turning={"result": "Unable to verify", "center_mm": None}, evidence=[],
                      anomaly=str(error))
        return report
    evidence = [{"mark": key, "element_id": str(element.Id), "unique_id": element.UniqueId,
                 "bounds_mm": bounds[key], "solid_box_verified": full_box(element)}
                for elements, bounds in ((walls, wall_bounds), (solids, solid_bounds))
                for key, element in elements.items()]
    obstacles = [item["bounds_mm"] for item in evidence]
    routes = check_routes(ROUTE_FLOOR, obstacles, ROUTE_START, DESTINATIONS, ROUTE_SQUARE_MM, ROUTE_MARGIN_MM)
    room = (wall_bounds["south-2"][2], wall_bounds["outside-south"][3],
            wall_bounds["outside-east"][0], wall_bounds["south-segment-3"][1])
    turning = check_turning(room, obstacles, 1500, ROUTE_MARGIN_MM)
    if not all(item["solid_box_verified"] for item in evidence):
        # Outer boxes can witness a positive path, but an unconfirmed box cannot prove a barrier.
        for row in [*routes.values(), turning]:
            if row["result"] == "Fail":
                row["result"] = "Unable to verify"
        report["anomaly"] = "At least one element lacks rectangular-solid evidence. Negative conclusions are withheld."
    report.update(routes=routes, wc_bounds_mm=room, turning=turning, evidence=evidence)
    return report


def route_report_html(report):
    rows = []
    for name, result in report["routes"].items():
        path = result["path_mm"]
        points = " → ".join("({:.1f}, {:.1f})".format(*point) for point in path) if path else "No positive witness"
        rows.append("<tr><th scope='row'>{}</th><td>{}</td><td>{}</td></tr>".format(
            escape(name), escape(result["result"]), points))
    center = report["turning"]["center_mm"]
    turn = escape(report["turning"]["result"]) + (" at ({:.1f}, {:.1f}) mm".format(*center) if center else "")
    return ("<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' "
            "content='width=device-width, initial-scale=1'><title>Health-post route audit</title>"
            "<style>body{max-width:900px;margin:2rem auto;padding:0 1rem;font:1rem/1.5 system-ui;color:#183047}"
            "table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:.6rem;border-bottom:1px solid #bac9d5}"
            "h1,h2{line-height:1.2}</style><h1>Health-post route audit</h1><p>" + escape(report["model"]) +
            "</p><p>" + escape(report["scope"]) + "</p><p>" + escape(report.get("anomaly", "")) +
            "</p><h2>800 mm travel disk</h2><table><thead><tr><th>Destination</th><th>Result</th>"
            "<th>Witness centerline in mm</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
            "<h2>1,500 mm WC turning disk</h2><p>" + turn +
            "</p><p><a href='route-audit.json'>Download measured geometry and element IDs</a></p>"
            "<h2>Evidence still needed</h2><ul>" +
            "".join("<li>" + escape(item) + "</li>" for item in report["manual_review"]) + "</ul></html>")


def write_route_audit(model):
    report = audit_routes(model)
    root = Path(model.PathName).parent / "route-audit-runs"
    os.makedirs(str(root), exist_ok=True)
    output = Path(mkdtemp(prefix="audit-", dir=str(root)))
    with (output / "route-audit.json").open("w", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    with (output / "index.html").open("w", encoding="utf-8") as stream:
        stream.write(route_report_html(report))
    return [[name, row["result"], row["path_mm"]] for name, row in report["routes"].items()] + [
        ["Accessible WC turning disk", report["turning"]["result"], report["turning"]["center_mm"]],
        [report.get("anomaly", ""), str(output / "index.html"), str(output / "route-audit.json")]]
