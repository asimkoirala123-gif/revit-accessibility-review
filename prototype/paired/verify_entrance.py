"""Compare Dynamo reports and independent Revit measurements to the fixed expectations."""

import csv
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = HERE.parents[1] / "models" / "paired"
REPORTS = MODELS / "entrance-reports"
SOURCE_SHA256 = "bc547fe94274a17abbea89330fcf8800b85652e0b8e25562b153c102af3d99dc"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def near(value, expected, tolerance=0.01):
    return value is not None and math.isclose(value, expected, rel_tol=0, abs_tol=tolerance)


def verify():
    require(digest(MODELS / "Autodesk_Basic_Source.rvt") == SOURCE_SHA256, "Publisher RVT has changed")
    graph = load(HERE / "Paired_Entrance_Screen.dyn")
    code = next(node["Code"] for node in graph["Nodes"] if node["NodeType"] == "PythonScriptNode")
    source_hash = hashlib.sha256(code.split("\n", 1)[1].encode()).hexdigest()
    expected = load(HERE / "entrance-expected.json")
    second = {row["model"]: row for row in load(REPORTS / "independent-face-measurements.json")}
    baseline_settings = None
    baseline_ids = None
    for file, variant in (("Entrance_Baseline", "baseline"), ("Entrance_Barriers", "variant")):
        rvt = file + ".rvt"
        report = load(REPORTS / (file + ".json"))
        witness = second[rvt]
        require(report["model"] == rvt and report["saved_rvt_sha256"] == digest(MODELS / rvt), file + " hash")
        require(report["embedded_graph_source_sha256"] == source_hash, file + " graph hash")
        require(report["profile"] == "Draft NBC §5.2 Category 2" and report["source"] == expected["source"],
                file + " source profile")
        ids = {role: item["element_id"] for role, item in report["evidence"].items()}
        require(ids == witness["element_ids"], file + " witness must use the same elements")
        if baseline_settings is not None:
            require(baseline_settings == report["settings"] and baseline_ids == ids, "Pair settings or IDs differ")
        baseline_settings, baseline_ids = report["settings"], ids
        for dimension in ("ramp_rise_mm", "ramp_run_mm"):
            require(near(witness[dimension], expected[variant][dimension])
                    and near(report[dimension], witness[dimension]), file + " " + dimension)
        with (REPORTS / (file + ".csv")).open(encoding="utf-8", newline="") as stream:
            csv_rows = {row["check"]: row for row in csv.DictReader(stream)}
        limits = {"ramp_running_slope_pct": 100 / 12, "ramp_clear_width_mm": 1000,
                  "top_landing_depth_mm": 1200, "main_door_clear_width_mm": 900, "threshold_height_mm": 12}
        require(len(csv_rows) == len(report["findings"]) == len(limits), file + " must contain all five checks")
        custom_settings = dict(report["settings"], door_width_mm=820.0)
        custom_hash = hashlib.sha256(json.dumps(custom_settings, sort_keys=True).encode()).hexdigest()[:12]
        custom = load(REPORTS / (file + "_custom_" + custom_hash + ".json"))
        require(custom["settings"] == custom_settings and custom["profile"] == "User-set comparison"
                and custom["saved_rvt_sha256"] == report["saved_rvt_sha256"]
                and custom["embedded_graph_source_sha256"] == source_hash, file + " custom provenance")
        custom_rows = {row["check"]: row for row in custom["findings"]}
        for row in report["findings"]:
            key = row["check"]
            target, expected_result = expected[variant][key]
            csv_row = csv_rows[key]
            is_maximum = key in ("ramp_running_slope_pct", "threshold_height_mm")
            satisfies_limit = witness[key] <= limits[key] if is_maximum else witness[key] >= limits[key]
            independent_result = "Pass" if satisfies_limit else "Fail"
            require(near(row["measured"], target) and near(witness[key], target) and near(row["limit"], limits[key])
                    and near(float(csv_row["measured"]), target) and near(float(csv_row["limit"]), limits[key])
                    and row["result"] == csv_row["result"] == expected_result == independent_result,
                    file + " " + key)
            custom_row = custom_rows[key]
            require(near(custom_row["measured"], target), file + " custom geometry changed for " + key)
            if key == "main_door_clear_width_mm":
                require(custom_row["limit"] == 820 and custom_row["result"] == "Pass", file + " custom door")
            else:
                require(custom_row["limit"] == row["limit"] and custom_row["result"] == row["result"],
                        file + " unrelated custom verdict changed for " + key)
            print(f"{file} | {key} | {row['measured']:.3f} {row['unit']} | {row['result']}")


if __name__ == "__main__":
    verify()
