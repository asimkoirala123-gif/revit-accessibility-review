"""Exercise repeated runs and interrupted exports on the local filesystem."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from prototype.paired.review_bundle import digest_file, write_review_run


def report(name):
    return {"model": name, "saved_rvt_sha256": "example", "model_modified": False, "revit": "example",
            "profiles": [{"id": "nepal", "name": "Nepal", "score_pct": 40,
                          "passed": 2, "failed": 3, "unable": 0, "total": 5}]}


def export(data, scratch):
    paths = [Path(scratch) / ("report" + suffix) for suffix in (".html", ".json", ".csv")]
    paths[0].write_text(data["model"], encoding="utf-8")
    if data["model"] == "interrupted.rvt":
        raise OSError("Injected export failure after writing HTML")
    for path in paths[1:]:
        path.write_text(data["model"], encoding="utf-8")
    return paths


class ReviewBundleTests(unittest.TestCase):
    def test_repeated_runs_preserve_the_first_manifest(self):
        with TemporaryDirectory() as root:
            arguments = (root, "compare", ["first.rvt"], report, export, "test-source")
            first, manifest, _ = write_review_run(*arguments)
            second, _, _ = write_review_run(*arguments)
            self.assertNotEqual(first, second)
            self.assertEqual(json.loads((first / "manifest.json").read_text(encoding="utf-8")), manifest)
            self.assertEqual(digest_file(first / "index.html"), manifest["index_sha256"])
            for artifact in manifest["models"][0]["artifacts"]:
                self.assertEqual(digest_file(first / artifact["path"]), artifact["sha256"])

    def test_incomplete_export_and_missing_model_produce_a_partial_run(self):
        def inspect(name):
            if name == "missing.rvt":
                raise FileNotFoundError("Missing companion")
            return report(name)

        with TemporaryDirectory() as root:
            names = ["good.rvt", "interrupted.rvt", "missing.rvt"]
            run, manifest, reports = write_review_run(root, "compare", names, inspect, export, "test-source")
            self.assertEqual(manifest["status"], "Partial")
            self.assertEqual(list(reports), ["good.rvt"])
            self.assertEqual([item["stage"] for item in manifest["models"][1:]],
                             ["Write model reports", "Read model"])
            self.assertEqual({path.name for path in run.iterdir()}, {"model-1", "index.html", "manifest.json"})
            self.assertEqual(list(Path(root).iterdir()), [run])
            self.assertIn("Missing companion", (run / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
