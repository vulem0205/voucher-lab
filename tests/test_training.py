import io
import unittest
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from audit.verify import PREFIX
from eda.prepare import HEADER
from eda.statistics import FEATURES
from uplift.fit import (columns, estimator, fit_pair, matched_train, private_destination,
                        predict_pair, score_metrics)


class FitTests(unittest.TestCase):
    def test_only_approved_inputs(self):
        self.assertEqual(columns("primary"), FEATURES)
        self.assertEqual(columns("drop_pair"), [f for f in FEATURES if f not in {"f43", "f44"}])
        self.assertEqual(len(columns("restored")), 82)
        with self.assertRaises(ValueError):
            columns("F")
        with self.assertRaises(ValueError):
            private_destination(Path.cwd() / "outputs")
        with self.assertRaises(ValueError):
            private_destination(Path.home() / "OneDrive - org" / "weights")

    def test_hgb_contract(self):
        obj = estimator("primary")
        self.assertEqual((obj.max_iter, obj.max_leaf_nodes, obj.min_samples_leaf), (100, 15, 100))
        self.assertEqual((obj.learning_rate, obj.l2_regularization, obj.random_state),
                         (.05, 1., 20261215))
        self.assertEqual(obj.loss, "log_loss")
        self.assertIsNone(obj.class_weight)
        self.assertIs(obj.early_stopping, False)

    def test_separate_scalers_and_label_free_scoring(self):
        x = np.array([[0.], [1.], [2.], [3.], [4.], [5.], [6.], [7.]])
        z = np.repeat([0, 1], 4)
        y = np.array([1, 0, 0, 0, 1, 1, 0, 1])
        pair, info = fit_pair("logistic", x, z, y)
        for arm, mean in enumerate([1.5, 5.5]):
            self.assertEqual(pair[arm][0].mean_[0], mean)
            self.assertEqual(info[arm]["n"], 4)
        scores = predict_pair(pair, np.array([[1.5], [5.5]]))
        self.assertEqual(scores.shape, (2, 2))
        self.assertTrue(np.all((scores > 0) & (scores < 1)))
        with self.assertRaises(ValueError):
            fit_pair("logistic", x, z, z)

    def test_restore_only_matches_from_training_member(self):
        key = b",".join([b"1"] * 83)
        raw = HEADER + b"\ntrain_0,0,1," + key + b"\ntrain_1,1,1," + key + b".0\n"
        stream = io.BytesIO()
        with ZipFile(stream, "w") as z:
            z.writestr(PREFIX + "full_trainset.csv", raw)
        with ZipFile(stream) as z:
            self.assertEqual(matched_train(z, {key}).data_id.tolist(), ["train_0"])

    def test_observed_arm_scoring(self):
        stats = score_metrics(np.array([0, 1]), np.array([.25, .75]))
        self.assertAlmostEqual(stats["brier"], .0625)
        self.assertAlmostEqual(stats["logloss"], -np.log(.75))
        self.assertEqual(stats["auc"], 1)
        self.assertEqual(stats["bias"], 0.)
        with self.assertRaises(ValueError):
            score_metrics(np.array([0, 1]), np.array([np.nan, .4]))
