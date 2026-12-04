import json
import sys
import unittest
from pathlib import Path

PROTOTYPE = Path(__file__).resolve().parents[1] / "prototype"
sys.path.insert(0, str(PROTOTYPE / "jurisdictions"))
from rules import check_profiles, component_score, evaluate_component

PROFILES = list(check_profiles(json.loads((PROTOTYPE / "jurisdictions/profiles.v1.json").read_text(
    encoding="utf-8-sig"))).values())
NEW = {"building_use": "health_post", "work_type": "new"}


class JurisdictionRules(unittest.TestCase):
    def door(self, width, profile=1, uncertainty=0, **context):
        return evaluate_component(PROFILES[profile], NEW, {
            "kind": "door", "width_mm": width, "uncertainty_mm": uncertainty,
            "context": {"required_access_scope": True, "ordinary_projections": True, "opening_depth_mm": 150,
                        "opening_role": "main", "approach": "external_public", "building_condition": "new", **context},
        })

    def ramp(self, rise, going, settings=NEW, profile=1, uncertainty=0, **context):
        return evaluate_component(PROFILES[profile], settings, {
            "kind": "ramp", "rise_mm": rise, "run_mm": going, "uncertainty_mm": uncertainty,
            "context": {"required_access_scope": True, "table_1": True, **context},
        })

    def test_original_inch_boundary(self):
        self.assertEqual([self.door(v)["result"] for v in (812.79, 32 * 25.4, 812.81)],
                         ["Fail", "Pass", "Pass"])
        self.assertEqual(self.door(900, opening_depth_mm=625)["result"], "Fail")

    def test_draft_and_cross_jurisdiction(self):
        self.assertEqual(self.door(850)["result"], "Pass")
        self.assertEqual(self.door(850, profile=2)["result"], "Fail")
        draft = self.door(850, profile=0)
        self.assertEqual((draft["result"], draft["draft_comparison"]), ("Unable to verify", "Fail"))
        self.assertEqual(self.ramp(540, 7200, profile=2)["result"], "Fail")

    def test_ramp_boundary_and_exception(self):
        self.assertEqual([self.ramp(v, 1200)["result"] for v in (99.9, 100, 100.1)],
                         ["Pass", "Pass", "Fail"])
        existing = {**NEW, "work_type": "alteration"}
        self.assertEqual(self.ramp(76.2, 609.6, existing, existing_space_constraint=True)["result"], "Pass")
        self.assertEqual(self.ramp(101.6, 812.8, existing, existing_space_constraint=True)["result"], "Fail")
        self.assertEqual(self.ramp(76.2, 609.6, existing)["result"], "Unable to verify")

    def test_circular_turning_scope_and_boundary(self):
        def turning(diameter, profile=1, circular=True):
            return evaluate_component(PROFILES[profile], NEW, {
                "kind": "turning", "diameter_mm": diameter, "uncertainty_mm": 0,
                "context": {"required_access_scope": True, "circular_design_confirmed": circular},
            })
        self.assertEqual([turning(value)["result"] for value in (1180, 1524, 1700, None)],
                         ["Fail", "Pass", "Pass", "Unable to verify"])
        self.assertEqual(turning(1180, circular=False)["result"], "Unable to verify")
        self.assertEqual(turning(1700, profile=0)["result"], "Unable to verify")

    def test_evidence_and_coverage(self):
        rows = [self.door(850), self.door(810), self.door(None), self.door(850, required_access_scope=False)]
        self.assertEqual([r["result"] for r in rows], ["Pass", "Fail", "Unable to verify", "Not applicable"])
        self.assertEqual(component_score(rows)["coverage_pct"], 66.7)
        self.assertEqual(component_score(rows)["score_pct"], 50)

    def test_provisional_measurement_uncertainty(self):
        for value in (0.1, -1, None):
            self.assertEqual(self.door(812.8, uncertainty=value)["result"], "Unable to verify")
        self.assertEqual(self.door(900, uncertainty=0.1, opening_depth_mm=609.6)["result"], "Unable to verify")
        self.assertEqual(self.ramp(450, 5000, profile=0, uncertainty=0.1,
                                   rise_basis_confirmed=True)["draft_comparison"], "Unable to verify")
        self.assertEqual(self.ramp(100, 1200, uncertainty=0.1)["result"], "Unable to verify")
        self.assertEqual(self.ramp(300, 4000, profile=2, uncertainty=0.1)["result"], "Fail")
        self.assertEqual(self.ramp(285, 4000, profile=2, uncertainty=0.1)["result"], "Pass")
        self.assertEqual(self.ramp(76.2, 609.6, {**NEW, "work_type": "unconfirmed"},
                                   existing_space_constraint=True)["result"], "Unable to verify")

    def test_invalid_profile_status_rejected(self):
        from copy import deepcopy
        bad_profiles = {"schema_version": 1, "profiles": deepcopy(PROFILES)}
        bad_profiles["profiles"][0]["status"] = "draft"
        with self.assertRaises(ValueError):
            check_profiles(bad_profiles)
