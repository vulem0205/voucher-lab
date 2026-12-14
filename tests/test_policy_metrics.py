import unittest

import numpy as np

from policy.metrics import (components, curve, evaluate, intervals, summarize_curve,
                            verify_order, POLICIES)


class MetricTests(unittest.TestCase):
    def setUp(self):
        self.z = np.tile([1, 0, 1, 0], 5)
        self.y = np.tile([1, 0, 0, 1], 5)
        self.p = np.full(20, .5)
        self.g = np.arange(20)
        self.orders = {k: self.g.copy() for k in POLICIES}
        self.orders["R"] = np.r_[2, 3, 6, 7, 0, 1, 4, 5, 8:20]

    def test_adjusted_anchors_and_missing_support(self):
        data, excluded = components(self.z, self.y, {"overall": self.p, "pair": self.p*0},
                                    self.p, self.p)
        self.assertIn("pair", excluded)
        self.assertNotIn("pair_clip_ipw", data)
        np.testing.assert_allclose(data["overall_ipw"][0][:4], [0, 0, 0, 2])
        np.testing.assert_allclose(data["overall_ipw"][1][:4], [2, 0, 0, -2])
        np.testing.assert_allclose(data["overall_dr"][1][:4], [1, 1, -1, -1])
        np.testing.assert_allclose(data["overall_dr"][0][:4], [.5, -.5, .5, 1.5])

    def test_exact_curve_against_manual_repeats(self):
        for m in [7, 243]:
            gamma = np.stack([np.arange(m), np.ones(m)])
            idx = np.repeat(np.arange(m)[::-1], 1+np.arange(m)%3)
            cuts = np.arange(101)*len(idx)//100
            c = curve(gamma, idx, cuts)
            for j, k in enumerate(cuts):
                np.testing.assert_allclose(c[:, j], gamma[:, idx[:k]].sum(1)*10000/len(idx))
            q = cuts/len(idx)
            stats = summarize_curve(c[1:2], q[None, :], np.array([10000.]))
            self.assertAlmostEqual(stats["auuc"][0], 5000.)
            self.assertAlmostEqual(stats["qini_area"][0], 0.)

    def test_no_silent_partial_interval(self):
        self.assertEqual(intervals([1., 0., None]), {"point": 1., "ci": None, "missing": 1})
        self.assertEqual(intervals([2., 0., 4.])["ci"], [.1, 3.9])

    def test_validation_and_allocation(self):
        with self.assertRaises(ValueError):
            verify_order(np.array([1, 1, 0]), 3)
        result = evaluate(self.z, self.y, self.g, self.orders, {"overall": self.p},
                          self.p, self.p, draws=15)
        raw = result["raw"]["20"]
        self.assertEqual(raw["common"], 2)
        self.assertEqual(raw["D"]["point"], 2000.)
        self.assertIsNone(raw["D"]["ci"])
        method = result["methods"]["overall_ipw"]
        self.assertAlmostEqual(method["none"]["point"], 5000.)
        self.assertAlmostEqual(method["all"]["point"], 5000.)
        self.assertAlmostEqual(method["budgets"]["20"]["U_minus_R"]["point"], 2000.)
        self.assertAlmostEqual(method["budgets"]["20"]["R"]["value"]["point"], 3000.)
        self.assertAlmostEqual(method["budgets"]["20"]["R"]["per_slot"]["point"], -10000.)
        self.assertEqual(result["curves"]["overall_ipw"]["U"]["qini"]["point"][-1], 0.)
        self.assertEqual(result["economics"]["overall_ipw"]["20"]["R"][0]["cost_per_incremental"], None)
