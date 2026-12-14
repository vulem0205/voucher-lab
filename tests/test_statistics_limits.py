import unittest

import numpy as np

from eda.statistics import bootstrap


class LimitTests(unittest.TestCase):
    def test_bootstrap_does_not_hide_empty_cells(self):
        y = np.array([0, 1])
        result = bootstrap(y, y, np.arange(2), {}, {}, 8, draws=100)
        self.assertGreater(result["raw"]["missing"], 0)
        self.assertIsNone(result["raw"]["ci"])

    def test_repeated_profiles_keep_composition_and_gap(self):
        z = np.tile([1, 1, 0, 0, 1, 0], 8)
        y = np.tile([1, 1, 1, 0, 0, 0], 8)
        a = np.tile([True, True, True, False, False, False], 8)
        result = bootstrap(z, y, np.repeat(np.arange(8), 6), {},
                           {"cell_0": a, "cell_1": ~a}, 12, draws=40)
        np.testing.assert_allclose(result["composition"]["ci"], [1/3, 1/3])
        np.testing.assert_allclose(result["within"]["ci"], [0., 0.])
