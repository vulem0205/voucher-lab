import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from uplift.ranking import bootstrap, order_by_score
from uplift.validate import (build_scores, group_stats, load_scores, overlap,
                             split_groups, working_scores)


class ValidationTests(unittest.TestCase):
    def test_scores_share_the_treated_branch(self):
        p0, p1 = np.array([.4, .8]), np.array([.9, .6])
        scores = build_scores({k: (p0, p1) for k in ("primary", "logistic", "drop_pair", "restored")})
        np.testing.assert_array_equal(scores["U"], scores["R"] - scores["baseline"])
        np.testing.assert_array_equal(scores["R"], p1)
        self.assertLess(scores["U"][1], 0)

    def test_substituted_scores_refused(self):
        with TemporaryDirectory() as tmp:
            np.save(Path(tmp)/"primary.npy", np.array([1]))
            with self.assertRaises(ValueError):
                load_scores(Path(tmp), "primary", "0"*64, (2, 1))

    def test_effective_sample_and_adjustment(self):
        z, y = np.array([0, 1, 0, 1]), np.array([0, 1, 1, 1])
        p = np.array([.5, .5, .5, .25])
        diag = overlap(z, p)
        self.assertAlmostEqual(diag["arms"][1]["ess"], 36/20)
        self.assertEqual(diag["arms"][1]["max_weight"], 4.)
        scores, scenarios = working_scores(z, y, {"pair": p}, p, p)
        np.testing.assert_array_equal(scores["pair_ipw"], [0, 2, -2, 4])
        np.testing.assert_array_equal(scores["pair_dr"], scores["pair_clip_dr"])
        with self.assertRaises(ValueError):
            working_scores(z, y, {"pair": np.zeros(4)}, p, p)

    def test_groups_cover_every_row_and_reconcile(self):
        u, r = np.array([1, 1, 0, 0]), np.array([0, 1, 0, 1])
        masks = split_groups(u, r)
        np.testing.assert_array_equal(sum(masks.values()), np.ones(4))
        np.testing.assert_array_equal(masks["A"].astype(int)-masks["B"], u-r)
        z, y = np.array([0, 1, 0, 1]), np.array([1, 1, 0, 1])
        scores = {"baseline": y*.2, "R": y*.4, "U": y*.2}
        stats = group_stats(np.ones(4, bool), z, y, scores, y*.1)
        self.assertAlmostEqual(stats["gap"], .5)
        self.assertAlmostEqual(stats["predicted_gap"], .15)

    def test_bootstrap_retains_invalid_draws_and_recomputes_size(self):
        group = np.repeat(np.arange(2), [8, 4])
        ranks = {"U": np.arange(12), "R": np.arange(11, -1, -1)}
        d = bootstrap(group, ranks, np.arange(12)%2, np.ones((1, 12)), ["one"], 1, 50)
        raw = d["intervals"]["20"]["raw"]
        self.assertEqual(raw["swaps"]["ci"], [1, 3])
        self.assertEqual(raw["D"], dict(ci=None, missing=50))
        self.assertEqual(d["intervals"]["20"]["difference"]["one"]["ci"], [0., 0.])
