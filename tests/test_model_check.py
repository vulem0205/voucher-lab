import unittest

import numpy as np

from uplift.check import copies_in_top, decompose_swap, verify_reports
from uplift.ranking import allocate


class ModelCheckTests(unittest.TestCase):
    def test_independent_allocator_matches_explicit_copies(self):
        rng = np.random.default_rng(41)
        for n in (5, 23, 90):
            counts = rng.integers(0, 4, size=n)
            k = counts.sum()//5
            order = rng.permutation(n)
            np.testing.assert_array_equal(copies_in_top(order, counts, k), allocate(order, counts, k))

    def test_score_minus_observed_is_explained_even_with_unequal_arm_sizes(self):
        # Bookkeeping fixture only. Two branches in each swap group.
        p0 = np.array([.1, .15, .8, .6, .2])
        p1 = np.array([.4, .35, .85, .65, .4])
        z = np.array([0, 1, 0, 1, 0])
        y = np.array([1, 0, 1, 1, 1])
        delta = np.array([2, 1, -1, -2, 0])
        result = decompose_swap(delta, 9, p0, p1, z, y)
        self.assertAlmostEqual(result["observed"], -10000/3)
        self.assertAlmostEqual(result["predicted"], 10000/3*((.3*2+.2)/3-.05))
        self.assertAlmostEqual(result["predicted"]-result["observed"],
                               result["residual_z1"]+result["residual_z0"]+result["mix"])
        with self.assertRaises(ValueError):
            decompose_swap(np.zeros(5), 9, p0, p1, z, y)

    def test_repeat_comparison_ignores_only_time(self):
        verify_reports({"data": [{"seconds": 1, "n": 1}]}, {"data": [{"seconds": 2, "n": 1}]})
        with self.assertRaises(ValueError):
            verify_reports({"score_seconds": 1, "n": 1}, {"score_seconds": 1, "n": 2})
