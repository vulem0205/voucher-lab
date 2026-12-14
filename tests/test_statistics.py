"""Algebraic unit fixtures, never used as observations."""
import hashlib
import unittest

import numpy as np

from eda.statistics import (decomposition, estimates, profile_ids, diagnostics,
                            bootstrap, crossfit, rank_groups, load_verified)


class StatisticsTests(unittest.TestCase):
    def test_validation_fold(self):
        keys = [b"x", b"z", b"x"]
        group, fold = profile_ids(keys)
        self.assertEqual(group[0], group[2])
        self.assertEqual(fold[0], int(hashlib.sha256(b"fold|20261217|x").hexdigest(), 16) % 5)
        self.assertEqual(fold[0], fold[2])

    def test_estimators_and_positivity(self):
        z = np.array([0, 1, 0, 1])
        y = np.array([0, 1, 0, 0])
        p = np.repeat(0.5, 4)
        ipw, dr = estimates(z, y, p, y, y)
        self.assertAlmostEqual(ipw.mean(), 0.5)
        self.assertAlmostEqual(dr.mean(), 0)
        for prob in [0, 1, np.nan]:
            with self.assertRaises(ValueError):
                estimates(z, y, np.repeat(prob, 4), y, y)

    def test_decomposition(self):
        z = np.array([1, 1, 0, 0, 1, 0])
        y = np.array([1, 1, 1, 0, 0, 0])
        group = np.array([0, 0, 0, 1, 1, 1])
        result = decomposition(z, y, group)
        self.assertAlmostEqual(result["composition"], 1/3)
        self.assertAlmostEqual(result["within"], 0)
        with self.assertRaises(ValueError):
            decomposition(z, y, z)

    def test_support(self):
        z = np.array([0, 0, 1, 1])
        diag = diagnostics(z, np.full(4, 0.5))
        self.assertAlmostEqual(diag["overlap"], 1)
        self.assertEqual(diag["arms"][0]["ess"], 2)
        self.assertEqual(diag["outside"], 0)

    def test_identical_scores_use_hash_order(self):
        ids = np.array([str(i) for i in range(10)])
        groups = rank_groups(np.ones(10), ids)
        order = sorted(range(10), key=lambda i: hashlib.sha256(f"tie|20261216|{i}".encode()).digest())
        self.assertEqual(list(groups[order]), [1,1,2,2,3,3,4,4,5,5])

    def test_bootstrap_pairs(self):
        z = np.tile([0, 1], 12)
        res = bootstrap(z, z, np.repeat(np.arange(12), 2),
                        {"identity": np.ones(len(z))}, {}, 123, draws=40)
        for method in ("identity", "raw"):
            self.assertEqual(res[method]["ci"], [1., 1.])
        self.assertEqual(res["raw"]["missing"], 0)

    def test_crossfit_holds_out_entire_fold(self):
        fold = np.repeat(np.arange(5), 8)
        z = np.tile([0, 1], 20)
        y = np.tile([0, 0, 1, 1], 10)
        x = np.arange(40).reshape(-1, 1)
        first = crossfit(x, z, y, z*0, fold)
        alt = y.copy()
        alt[:8] = 1
        second = crossfit(x, z, alt, z*0, fold)
        np.testing.assert_allclose(first[1][:8], second[1][:8])
        np.testing.assert_allclose(first[2][:8], second[2][:8])

    def test_forbid_final(self):
        with self.assertRaises(ValueError):
            load_verified(None, "F")
