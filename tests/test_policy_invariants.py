"""Independent checks on existing aggregates and small algebraic examples."""
import contextlib
import io
from itertools import combinations
import math
from pathlib import Path
import unittest

import numpy as np

from policy.decision import allocate
from policy.metrics import economic_grid
from policy.scenario import rows
from policy.verify import verify
from uplift.ranking import contrast

ROOT = Path(__file__).resolve().parents[1]


class PolicyInvariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.redirect_stdout(io.StringIO()):
            cls.data, cls.curves, cls.costs = verify(ROOT/"docs/phase05")

    def test_exact_k_maximizes_predicted_sum_even_when_last_slot_is_negative(self):
        values = [.5, .5, -.125, .25, -.5, -.25]
        ids = [f"item{i}" for i in range(len(values))]
        for k in range(len(values)+1):
            best = max(map(sum, combinations(values, k)))
            chosen = allocate(ids, values, k)
            self.assertEqual(len(set(chosen["indices"])), k)
            self.assertEqual(chosen["predicted_gain"], best)

    def test_swapping_rules_reverses_the_sign_and_preserves_both_denominators(self):
        u = np.array([1, 1, 0, 0, 1, 0, 1, 0])
        r = np.array([0, 0, 1, 1, 1, 0, 1, 0])
        z = np.array([1, 0, 1, 0, 1, 1, 0, 1])
        y = np.array([1, 0, 0, 1, 1, 0, 0, 0])
        a, b = contrast(u, r, z, y), contrast(r, u, z, y)
        for key in ("common", "k", "n", "swaps"):
            self.assertEqual(a[key], b[key])
        for key in ("D", "per_swap"):
            self.assertEqual(a[key], -b[key])
        self.assertEqual(a["D"], a["per_swap"]*a["swaps"]/len(y))

    def test_economic_interval_pairs_each_gain_with_its_resampled_share(self):
        # Index 0 is the point. Both draws have net 0 at ratio 0.005 despite different gains.
        examples = economic_grid(np.array([9., 5., 15.]), np.array([.2, .1, .3]))
        case, = (item for item in examples if item["ratio"] == .005)
        self.assertAlmostEqual(case["net"], -1.)
        np.testing.assert_allclose(case["ci"], [0., 0.], atol=1e-14)

    def test_clipped_aliases_duplicate_the_full_registered_tables(self):
        aliases = self.data["identical_clipped"]
        self.assertEqual(len(aliases), 6)
        for alias, original in aliases.items():
            self.assertNotIn(original, aliases)
            for table in (self.data["methods"], self.curves, self.costs):
                self.assertEqual(table[alias], table[original])

    def test_all_prices_reconcile_and_common_unit_cost_cancels_for_equal_slots(self):
        methods = set(self.data["methods"])-set(self.data["identical_clipped"])
        policies = {"U", "R", "baseline", "linear", "linear_R", "random"}
        compared = 0
        for pct in (5, 10, 20, 40):
            key = str(pct)
            n = self.data["n"]
            share = (n*pct//100)/n
            for index, cost in enumerate((0., .0025, .005, .01, .02)):
                actual = rows(self.data, self.costs, pct, 1., cost)
                by_key = {(item["method"], item["policy"]): item for item in actual}
                self.assertEqual(len(actual), len(by_key))
                self.assertEqual(set(by_key), {(m, p) for m in methods for p in policies})
                for (m, p), item in by_key.items():
                    expected = self.costs[m][key][p][index]
                    self.assertEqual(expected["ratio"], cost)
                    self.assertEqual(item["interval"], expected["ci"])
                    for field in ("net", "spend", "cost_per_incremental", "break_even_ratio"):
                        self.assertEqual(item[field], expected[field])
                    self.assertAlmostEqual(item["spend"], 10000*share*cost)
                    self.assertAlmostEqual(item["net"], item["gain"]-10000*share*cost)
                    compared += 1
                for m in methods:
                    paired = self.data["methods"][m]["budgets"][key]["U_minus_R"]["point"]
                    gap = by_key[m, "U"]["net"]-by_key[m, "R"]["net"]
                    self.assertTrue(math.isclose(gap, paired, abs_tol=1e-10, rel_tol=0))
        self.assertEqual(compared, 720)
