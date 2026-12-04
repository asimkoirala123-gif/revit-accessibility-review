"""Verify a live review bundle against historical and independently measured evidence."""

import hashlib
import re
import sys
from pathlib import Path

from verify_entrance import HERE, MODELS, digest, load, near, require


def verify(folder):
    manifest = load(folder / "manifest.json")
    graph = load(HERE / "Paired_Entrance_Review.dyn")
    code = next(node["Code"] for node in graph["Nodes"] if node["NodeType"] == "PythonScriptNode")
    source = hashlib.sha256(code.split("\n", 1)[1].encode()).hexdigest()
    require(manifest["run_id"] == folder.name and manifest["graph_source_sha256"] == source,
            "Graph or run identity differs")
    require(manifest["selection"] == "compare" and manifest["status"] == "Complete", "Need a complete comparison")
    index = folder / "index.html"
    require(digest(index) == manifest["index_sha256"], "Index hash differs")
    result_index = index.read_text(encoding="utf-8")
    witness = {row["model"]: row for row in load(MODELS / "profile-reports" / "independent-face-measurements.json")}
    require({item["model"] for item in manifest["models"]} == set(witness), "Expected both saved comparison models")
    for model in manifest["models"]:
        name = model["model"]
        require(model["status"] == "Complete" and len(model["artifacts"]) == 3, name + " incomplete export")
        files = {}
        for artifact in model["artifacts"]:
            path = folder / artifact["path"]
            require(path.resolve().is_relative_to(folder.resolve()) and path.stat().st_size == artifact["bytes"]
                    and digest(path) == artifact["sha256"] and artifact["path"] in result_index,
                    name + " invalid artifact " + artifact["path"])
            files[path.suffix] = path
        data = load(files[".json"])
        original = load(MODELS / "profile-reports" / (name.removesuffix(".rvt") + "_compare.json"))
        require(data["saved_rvt_sha256"] == original["saved_rvt_sha256"] == model["saved_rvt_sha256"]
                == digest(MODELS / name), name + " saved model differs")
        require(data["embedded_graph_source_sha256"] == source and data["profiles"] == original["profiles"],
                name + " results differ from the verified checker")
        html = files[".html"].read_text(encoding="utf-8")
        targets = set(re.findall('href="#([^"]+)"', html))
        ids = set(re.findall(' id="([^"]+)"', html))
        require(targets <= ids and "Findings to review" in html and "@media print" in html,
                name + " action links or print rules are missing")
        for profile in data["profiles"]:
            for row in profile["findings"]:
                require(near(row["measured"], witness[name][row["check"]]), name + " independent measurement differs")
        print(name + " | artifact hashes, prior verdicts and independent measurements verified")


if __name__ == "__main__":
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else max(
        path.parent for path in (MODELS / "profile-review-runs").glob("*/manifest.json"))
    verify(directory)
