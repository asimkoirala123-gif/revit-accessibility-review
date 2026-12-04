"""Verify saved model evidence, independent measurements, verdicts and report links."""

import csv
import hashlib
import re

from verify_entrance import HERE, MODELS, SOURCE_SHA256, digest, load, near, require

REPORTS = MODELS / "profile-reports"


def verify():
    require(digest(MODELS / "Autodesk_Basic_Source.rvt") == SOURCE_SHA256, "Publisher RVT changed")
    graph = load(HERE / "Paired_Entrance_Profiles.dyn")
    code = next(node["Code"] for node in graph["Nodes"] if node["NodeType"] == "PythonScriptNode")
    source_hash = hashlib.sha256(code.split("\n", 1)[1].encode()).hexdigest()
    expected = load(HERE / "profile-expected.json")
    witness = {row["model"]: row for row in load(REPORTS / "independent-face-measurements.json")}
    for model, truth in expected["fixture"].items():
        basename = model.removesuffix(".rvt")
        report_base = REPORTS / (basename + "_compare")
        report = load(report_base.with_suffix(".json"))
        require(report["model"] == model and report["saved_rvt_sha256"] == digest(MODELS / model)
                and report["embedded_graph_source_sha256"] == source_hash, model + " provenance mismatch")
        require(report["vertical_sill"] and report["selection"] == "compare", model + " comparison two-profile evidence")
        with report_base.with_suffix(".csv").open(encoding="utf-8", newline="") as stream:
            csv_rows = {(row["profile"], row["check"]): row for row in csv.DictReader(stream)}
        require(len(csv_rows) == 10 and len(report["profiles"]) == 2, model + " missing data")
        html = report_base.with_suffix(".html").read_text(encoding="utf-8")
        links = set(re.findall('href="#([^"]+)"', html))
        ids = set(re.findall(' id="([^"]+)"', html))
        require(links <= ids and len(ids) == 10 and len(links) >= 8, model + " invalid graphic links")
        independent = witness[model]
        require(independent["element_ids"] == {key: e["element_id"] for key, e in report["evidence"].items()},
                model + " geometry IDs changed")
        for dimension in ("rise_mm", "run_mm"):
            key = "ramp_" + dimension
            require(near(report[key], truth[dimension]) and near(independent[key], truth[dimension]),
                    model + " " + dimension)
        for profile in report["profiles"]:
            name = profile["id"]
            require([r["check"] for r in profile["findings"]] == expected["order"], model + " unexpected check order")
            results = truth[name]
            require(profile["passed"] == results.count("Pass") and profile["failed"] == results.count("Fail")
                    and profile["unable"] == 0 and profile["total"] == 5
                    and profile["score_pct"] == results.count("Pass") * 20
                    and len(profile["manual_review"]) == 4, model + " invalid score")
            for row, value, limit, verdict in zip(profile["findings"], truth["dimensions"], expected["limits"][name], results):
                key = row["check"]
                csv_row = csv_rows[name, key]
                require(near(row["measured"], value) and near(independent[key], value)
                        and near(row["limit"], limit) and near(float(csv_row["limit"]), limit)
                        and row["result"] == csv_row["result"] == verdict and row["action"] == csv_row["action"],
                        model + " " + name + " " + key)
                if verdict == "Fail":
                    require(row["action"] in html, model + " missing graphical correction")
            print("{} | {} | {}/5 pass | {}".format(model, name, profile["passed"], ", ".join(results)))
        for name in ("nepal", "usa"):
            single_path = REPORTS / (basename + "_" + name + ".json")
            if single_path.exists():
                single = load(single_path)
                require(single["selection"] == name and single["profiles"] ==
                        [item for item in report["profiles"] if item["id"] == name], model + " single-profile mismatch")


if __name__ == "__main__":
    verify()
