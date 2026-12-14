import unittest

from policy.scenario import priced_case, rows


class ScenarioTests(unittest.TestCase):
    def test_exact_ratio_rescales_paired_interval(self):
        result = priced_case(12, .2, 10., .05, [{"ratio": .005, "ci": [-2, 5]}])
        self.assertAlmostEqual(result["net"], 20)
        self.assertEqual(result["interval"], [-20, 50])
        self.assertAlmostEqual(result["cost_per_incremental"], 100/12)

    def test_other_ratio_never_invents_an_interval(self):
        result = priced_case(-.4, .2, 3, .1, [{"ratio": .005, "ci": [-2, 5]}])
        self.assertIsNone(result["interval"])
        self.assertIsNone(result["cost_per_incremental"])

    def test_reject_unregistered_capacity(self):
        with self.assertRaises(ValueError):
            rows({}, {}, 22, 1, 0)
