import math
import unittest

from prototype.route_search import check_routes, check_turning


class RouteSearchTests(unittest.TestCase):
    def test_alternative_path_clears_barrier_and_boundary(self):
        obstacle = (3000, 0, 3800, 3600)
        result = check_routes((0, 0, 6000, 5200), [obstacle], (1000, 1600), {"WC": (5000, 1600)}, 800, 0.1)["WC"]
        self.assertEqual(result["result"], "Pass")
        path = result["path_mm"]
        self.assertGreater(max(y for _, y in path), 4000)
        for a, b in zip(path, path[1:]):
            bounds = tuple(map(min, zip(a, b))) + tuple(map(max, zip(a, b)))
            dx = max(0, bounds[0] - obstacle[2], obstacle[0] - bounds[2])
            dy = max(0, bounds[1] - obstacle[3], obstacle[1] - bounds[3])
            self.assertGreater(math.hypot(dx, dy), 400)

    def test_sole_770mm_gap_cannot_pass_800mm_disk(self):
        walls = [(2800, 0, 3000, 2000), (2800, 2770, 3000, 5000)]
        result = check_routes((0, 0, 6000, 5000), walls, (1000, 2300), {"WC": (5000, 2300)}, 800, 0.1)
        self.assertEqual(result["WC"]["result"], "Fail")
        self.assertIsNone(result["WC"]["path_mm"])

    def test_turning_can_find_a_center_and_withhold_uncertain_results(self):
        result = check_turning((0, 0, 3000, 2500), [(0, 0, 1300, 2000)], 1500, 0.1)
        self.assertEqual(result["result"], "Pass")
        self.assertGreater(result["center_mm"][0], 2050)
        self.assertEqual(check_turning((0, 0, 1200, 2500), [], 1500, 0.1)["result"], "Fail")
        self.assertEqual(check_turning((0, 0, 1500, 2500), [], 1500, 0.1)["result"], "Unable to verify")


if __name__ == "__main__":
    unittest.main()
