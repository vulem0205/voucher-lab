import hashlib
import unittest

import numpy as np

from uplift.ranking import (allocate, contrast, interval, order_by_score, paired_draw,
                            resample_counts, swap_statistics)


class RankTests(unittest.TestCase):
    def test_descending_and_hash_ties_even_if_all_negative(self):
        ids = np.array(["test_10", "test_11", "test_12", "test_13", "test_14"])
        scores = np.array([-1., -.2, -.2, -.4, -.3])
        order = order_by_score(scores, ids)
        want = sorted(range(5), key=lambda i: (-scores[i], hashlib.sha256(
            f"tie|20261216|{ids[i]}".encode()).digest(), ids[i]))
        np.testing.assert_array_equal(order, want)
        reverse = order_by_score(scores[::-1], ids[::-1])
        np.testing.assert_array_equal(ids[order], ids[::-1][reverse])
        self.assertEqual(allocate(order, np.ones(5, int), 1).sum(), 1)
        for bad, names in [(scores, np.repeat("x", 5)), (np.full(5, np.inf), ids)]:
            with self.assertRaises(ValueError):
                order_by_score(bad, names)

    def test_multiplicity_crossing_the_boundary(self):
        order = np.array([2, 0, 3, 1])
        counts = np.array([4, 3, 0, 2])
        for k in range(10):
            want = np.bincount(np.repeat(order, counts[order])[:k], minlength=4)
            np.testing.assert_array_equal(allocate(order, counts, k), want)

    def test_two_denominators_and_swap_sign(self):
        z = np.array([1, 0, 1, 0, 1, 0, 1, 0])
        y = np.array([1, 0, 0, 1, 0, 0, 1, 0])
        a = np.array([1, 1, 0, 0, 1, 0, 0, 0])
        b = np.array([0, 0, 1, 1, 1, 0, 0, 0])
        stats = swap_statistics(a-b, 2*z+y, 8)
        self.assertEqual(stats["D"], 5000)
        self.assertEqual(stats["per_swap"], 20000)
        self.assertEqual(stats["gA"], 1.)
        self.assertEqual(stats["gB"], -1.)
        self.assertEqual(contrast(a, b, z, y)["common"], 1)
        with self.assertRaises(ValueError):
            contrast(a, np.zeros(8), z, y)

    def test_identical_vs_unobserved(self):
        code = np.array([0, 2, 1, 0])
        same = swap_statistics(np.zeros(4), code, 4)
        self.assertEqual(same["D"], 0)
        self.assertIsNone(same["per_swap"])
        absent = swap_statistics(np.array([1, 0, -1, 0]), code, 4)
        self.assertIsNone(absent["D"])
        self.assertEqual(interval([None, 10]), {"ci": None, "missing": 1})

    def test_whole_profile_and_same_replicate_for_gamma(self):
        group = np.array([0, 1, 0, 1, 2])
        counts = resample_counts(group, 3, np.random.default_rng(12))
        self.assertEqual(counts[0], counts[2])
        self.assertEqual(counts[1], counts[3])
        weights = np.array([2, 0, 1, 1, 2, 1, 0, 1, 2, 1, 2])
        n = int(weights.sum())
        order = np.arange(len(weights))
        gamma = np.array([order * .01, order * -.02])
        ranks = {"U": order, "R": order[::-1]}
        values = paired_draw(weights, ranks, order % 4, gamma, (20,))
        k = n//5
        u = np.repeat(order, weights)[:k]
        r = np.repeat(order[::-1], weights[::-1])[:k]
        self.assertEqual(values["20"]["raw"]["swaps"], k)
        np.testing.assert_allclose(values["20"]["U"], gamma[:, u].sum(1)*10000/n)
        np.testing.assert_allclose(values["20"]["difference"],
                                   (gamma[:, u].sum(1)-gamma[:, r].sum(1))*10000/n)
        np.testing.assert_allclose(values["20"]["random"], gamma @ weights * (10000*k/n**2))
        np.testing.assert_allclose(values["20"]["U_minus_random"],
                                   values["20"]["U"]-values["20"]["random"])
