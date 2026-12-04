import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

PROTOTYPE = Path(__file__).resolve().parents[1] / "prototype"
sys.path.insert(0, str(PROTOTYPE / "jurisdictions"))
import issue_schedule
import profile_import
from rules import check_profiles, evaluate_component, validate_limits

# Mirror the Dynamo node's single embedded namespace.
profile_import.check_profiles = check_profiles
profile_import.validate_limits = validate_limits
DATA = PROTOTYPE / "jurisdictions"


class ProfileImportAndSchedule(unittest.TestCase):
    def test_import_supports_every_bundled_evaluator_family(self):
        bundled = json.loads((DATA / "profiles.v1.json").read_text(encoding="utf-8-sig"))
        drafts = json.loads((DATA / "profile-import-examples.v1.json").read_text(encoding="utf-8-sig"))
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "good.json").write_text(json.dumps(drafts))
            bad = drafts["profiles"][0].copy()
            bad["id"] = "bad-status"
            bad["status"] = "Verified"
            (folder / "bad.json").write_text(json.dumps(dict(schema_version=1, profiles=[bad])))
            loaded, errors = profile_import.load_review_profiles(bundled, folder)
        self.assertEqual(len(errors), 1)
        self.assertEqual(len(loaded), 6)
        for draft in drafts["profiles"]:
            profile = loaded[draft["id"]]
            result = evaluate_component(profile, {"building_use": "health_post", "work_type": "new"},
                                        {"kind": "door", "width_mm": 600, "uncertainty_mm": 0,
                                         "context": {"required_access_scope": True, "opening_role": "main",
                                                     "ordinary_projections": True, "opening_depth_mm": 150,
                                                     "approach": "external_public", "building_condition": "new"}})
            self.assertEqual(result["result"], "Unable to verify")
            self.assertEqual(result["draft_comparison"], "Fail")

    def test_schedule_filters_and_preserves_missing_measurements(self):
        findings = [
            {"kind": "door", "location": "=Door", "result": "Fail", "measured": 780, "limit": 812.8,
             "element_ids": ["204"]},
            {"kind": "ramp", "location": "<Landing>", "result": "Unable to verify", "evidence_issue": "Load link"},
            {"kind": "door", "result": "Pass"},
            {"kind": "ramp", "result": "Not applicable"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            csv_file, html_file = map(Path, issue_schedule.write_findings_schedule(Path(directory) / "run", "Clinic", findings))
            with csv_file.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([row["state"] for row in rows], ["Fail", "Unable to verify"])
            self.assertEqual(rows[0]["location"], "'=Door")
            self.assertEqual(rows[1]["measured"], "")
            self.assertIn("&lt;Landing&gt;", html_file.read_text(encoding="utf-8"))

    def test_schedule_reports_secondary_limit(self):
        row = issue_schedule.findings_schedule_rows([{
            "kind": "ramp", "result": "Fail", "measured": 11.1, "limit": 12.5, "unit": "%",
            "additional_limit": {"measurement": "rise (mm)", "measured": 100, "limit": 76.2, "result": "Fail"},
        }])[0]
        self.assertEqual((row["measured"], row["required"], row["unit"]), (100, 76.2, "mm"))
        self.assertIn("rise", row["check"])

    def test_doors_entrances_and_ramps_have_distinct_categories(self):
        findings = [
            {"kind": "door", "result": "Fail", "location": "Clinic Entrance Barriers / Room 5"},
            {"kind": "door", "result": "Fail", "location": "Lobby", "context": {"opening_role": "main"}},
            {"kind": "ramp", "result": "Fail", "location": "Entrance flight 2"},
        ]
        rows = issue_schedule.findings_schedule_rows(findings)
        self.assertEqual({row["category"] for row in rows}, {"Door", "Entrance", "Ramp"})
        self.assertEqual(next(row for row in rows if "Clinic Entrance Barriers" in row["location"])["category"], "Door")
