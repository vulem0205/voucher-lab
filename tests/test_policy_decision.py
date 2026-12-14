import hashlib
import unittest

import numpy as np

from policy.decision import allocate, compare, economy


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.ids = ["t0", "t1", "t2", "t3"]
        self.u = np.array([.03, -.07, .04, .01])

    def test_exact_capacity_and_optional_floor(self):
        fixed = allocate(self.ids, self.u, 4)
        self.assertEqual(fixed["indices"].tolist(), [2, 0, 3, 1])
        self.assertAlmostEqual(fixed["predicted_gain"], .01)
        self.assertEqual(allocate(self.ids, self.u, 4, threshold=.02)["indices"].tolist(), [2, 0])
        self.assertEqual(allocate(self.ids, self.u, 0)["k"], 0)
        self.assertIsNone(allocate(self.ids, self.u, 0)["cutoff"])

    def test_common_uplift_and_different_rankings(self):
        policies = compare(self.ids, self.u, {"response": [1., 3., 4., 2.], "U": self.u}, 2)
        self.assertAlmostEqual(policies["response"]["predicted_gain"], -.03)
        self.assertAlmostEqual(policies["U"]["predicted_gain"], .07)

    def test_ties_and_invalid_values(self):
        expected = sorted(range(4), key=lambda i: hashlib.sha256(
            ("tie|20261216|"+self.ids[i]).encode()).digest())
        self.assertEqual(allocate(self.ids, [.1]*4, 2)["indices"].tolist(), expected[:2])
        for k in [-1, 1.5, True, 5]:
            with self.assertRaises(ValueError):
                allocate(self.ids, self.u, k)
        for bad in [[.1], [1, 2, 1, 0], [0, 0, np.nan, 1]]:
            with self.assertRaises(ValueError):
                allocate(self.ids, bad, 1)

    def test_economics_and_unbounded_cost(self):
        result = economy(10., .2, value=20., cost=.1)
        self.assertEqual(result["net"], 0.)
        self.assertEqual(result["break_even_ratio"], .005)
        self.assertEqual(result["cost_per_incremental"], 20.)
        self.assertIsNone(economy(-1., .1, 1., .1)["cost_per_incremental"])
        self.assertIsNone(economy(-1., .1, 1., .1)["break_even_ratio"])
        self.assertIsNone(economy(0., 0., 1., .1)["break_even_ratio"])
        for args in [(10, .1, 0, 1), (1, 0, 1, 0), (0, 1.1, 2, 1), (10, .1, 1, -1)]:
            with self.assertRaises(ValueError):
                economy(*args)
