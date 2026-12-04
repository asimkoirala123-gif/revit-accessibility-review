"""Check that missing evidence and inapplicable shortcuts never produce a pass."""

import unittest

from prototype.paired.profile_rules import CHECKS, measure_profile, rules


class EntranceProfilesTests(unittest.TestCase):
    def test_nepal_uses_both_rise_bands_and_flags_uncertain_transition(self):
        self.assertEqual(rules("nepal", 440, True)[0][0], 12.5)
        self.assertIsNone(rules("nepal", 450, True)[0][0])
        self.assertAlmostEqual(rules("nepal", 540, True)[0][0], 100 / 12)

    def test_unknown_sill_shape_cannot_pass_on_height_alone(self):
        data = {"ramp_rise_mm": 540, "ramp_run_mm": 7200, "findings": []}
        for index, ((key, _, _), value) in enumerate(zip(CHECKS, (7.5, 1100, 1650, 960, 10))):
            data["findings"].append({"check": key, "measured": value, "unit": "%" if index == 0 else "mm",
                                     "margin": 0.01 if index == 0 else 0.1, "element_ids": ["1"]})
        unknown = measure_profile(data, "usa", False)
        self.assertEqual(unknown["findings"][-1]["result"], "Unable to verify")
        self.assertEqual((unknown["score_pct"], unknown["unable"], unknown["status"]),
                         (80, 1, "Measurements incomplete"))
        known = measure_profile(data, "usa", True)
        self.assertEqual((known["findings"][-1]["result"], known["failed"]), ("Fail", 1))


if __name__ == "__main__":
    unittest.main()
