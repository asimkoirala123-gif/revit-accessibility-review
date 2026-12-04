"""Check the rectangular demo predicates without a Revit process."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "prototype"))
from geometry import corridor_width, path_witness, turning_diameter, threshold_status


class GeometryTests(unittest.TestCase):
    def test_corridor_uses_contiguous_clear_span(self):
        bounds = (0, 0, 6000, 2000)
        self.assertEqual(corridor_width(bounds, [(2000, 0, 2300, 300)]), 1700)
        self.assertEqual(corridor_width(bounds, [(2000, 900, 2300, 1100)]), 900)

    def test_corridor_includes_the_section_at_touching_obstacles(self):
        bounds = (0, 0, 2000, 2000)
        obstacles = [(0, 0, 1000, 200), (1000, 1800, 2000, 2000)]
        self.assertEqual(corridor_width(bounds, obstacles), 1600)

    def test_square_swept_footprint_includes_end_caps(self):
        points = [(0, 0), (1000, 0), (1000, 1000)]
        self.assertTrue(path_witness(points, 800, [(1401, 500, 1500, 850)]))
        self.assertFalse(path_witness(points, 800, [(1399, 1001, 1500, 1100)]))
        self.assertFalse(path_witness(points, 800, [(1400, 500, 1500, 850)]))

    def test_turning_witness_uses_distance_to_obstacle_corner(self):
        self.assertAlmostEqual(
            turning_diameter((1000, 1000), (0, 0, 2000, 2000),
                             [(1600, 1600, 1800, 1800)]),
            1697.05627485,
        )
        self.assertEqual(turning_diameter((1000, 1000), (0, 0, 2000, 2000),
                                          [(900, 900, 1100, 1100)]), 0)

    def test_borderline_revit_measurement_is_unresolved(self):
        self.assertEqual(threshold_status(799, 800, 0.01), "Fail")
        self.assertEqual(threshold_status(800, 800, 0.01), "Unable to verify")
        self.assertEqual(threshold_status(800, 800, 0), "Pass")
        self.assertEqual(threshold_status(801, 800, 0.01), "Pass")


if __name__ == "__main__":
    unittest.main()
