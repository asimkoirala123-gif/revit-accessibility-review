"""Recompute and verify the saved paired-run evidence without Dynamo."""

import csv
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAIR = HERE.parents[1] / "models" / "paired"
SOURCE_SHA256 = "bc547fe94274a17abbea89330fcf8800b85652e0b8e25562b153c102af3d99dc"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify():
    require(digest(PAIR / "Autodesk_Basic_Source.rvt") == SOURCE_SHA256, "Publisher file changed")
    graph_path = HERE / "Paired_Passage_Screen.dyn"
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    code = next(node["Code"] for node in graph["Nodes"] if node["NodeType"] == "PythonScriptNode")
    source_hash = hashlib.sha256(code.split("\n", 1)[1].encode()).hexdigest()
    scope = json.loads((PAIR / "pair-scope.json").read_text(encoding="utf-8"))
    contacts = []
    for stem, criterion, target, outcome in (("Passage_Baseline", 915, 2959, "Pass"),
                                            ("Passage_Obstructed", 915, 760, "Fail")):
        path = PAIR / "reports" / stem
        data = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        require(data["saved_rvt_sha256"] == digest(PAIR / (stem + ".rvt")), stem + " model changed")
        require(data["screen_graph_embedded_source_sha256"] == source_hash, stem + " graph source changed")
        require(data["scope"] == scope and data["minimum_mm"] == criterion, stem + " settings differ")
        with path.with_suffix(".csv").open(encoding="utf-8", newline="") as stream:
            csv_rows = list(csv.DictReader(stream))
        require(len(data["samples"]) == len(csv_rows) == 9, stem + " needs nine samples")
        expected_grid = [(s, h) for s in scope["station_offsets_mm"] for h in scope["probe_heights_mm"]]
        require([(r["station_mm"], r["height_mm"]) for r in data["samples"]] == expected_grid,
                stem + " sample grid differs")
        widths = []
        for sample, row in zip(data["samples"], csv_rows):
            width = 304.8 * math.dist(sample["left"]["point_internal_feet"],
                                      sample["right"]["point_internal_feet"])
            require(all(math.isclose(width, estimate, abs_tol=0.1) for estimate in
                        (target, sample["clear_mm"], sample["plane_projection_span_mm"],
                         float(row["measured_section_mm"]))), stem + " geometry distances disagree")
            require((row["left_unique_id"], row["right_unique_id"], row["result"]) ==
                    (sample["left"]["unique_id"], sample["right"]["unique_id"], outcome),
                    stem + " CSV evidence disagrees with JSON")
            widths.append(width)
        measured = min(widths)
        require(data["result"] == outcome == ("Pass" if measured >= criterion else "Fail") and
                math.isclose(measured, data["clear_mm"], abs_tol=0.1), stem + " verdict disagrees")
        contacts.append([(r["left"]["category"], r["left"]["unique_id"],
                          r["right"]["stable_reference"]) for r in data["samples"]])
        print(f"{stem}: {measured:.1f} mm vs {criterion} mm, {outcome} ({len(widths)} measurements)")
    require(len(set(contacts[0])) == len(set(contacts[1])) == 1, "Expected identical faces within each run")
    before, after = contacts[0][0], contacts[1][0]
    require(before[0] == "Walls" and after[0] == "Generic Models" and before[1] != after[1]
            and before[2] == after[2], "Expected only the left measuring face to change")
    witness = json.loads((PAIR / "reports" / "face-witness.json").read_text(encoding="utf-8"))
    require(len(witness["models"]) == 2, "Expected the direct Revit face evidence for both models")
    for model, (name, width) in zip(witness["models"], (("Passage_Baseline.rvt", 2959),
                                                       ("Passage_Obstructed.rvt", 760))):
        require(model["model"] == name and model["saved_rvt_sha256"] == digest(PAIR / name)
                and len(model["measurements"]) == 9 and all(
                    math.isclose(row["face_to_face_mm"], width, abs_tol=0.1)
                    for row in model["measurements"]), "Direct Revit face evidence disagrees: " + name)
    custom = json.loads((PAIR / "reports" / "Passage_Obstructed_700mm.json").read_text(encoding="utf-8"))
    require(custom["result"] == "Pass" and custom["minimum_mm"] == 700 and custom["source"] is None
            and custom["screen_graph_embedded_source_sha256"] == source_hash
            and custom["saved_rvt_sha256"] == digest(PAIR / "Passage_Obstructed.rvt")
            and math.isclose(custom["clear_mm"], 760, abs_tol=0.1), "Custom threshold evidence disagrees")
    print("Publisher and model checksums, embedded graph source, face changes and reports verified.")


if __name__ == "__main__":
    verify()
