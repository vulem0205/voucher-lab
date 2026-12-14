import unittest

import numpy as np


class AnalysisTests(unittest.TestCase):
    def test_distribution_diagnostics(self):
        from eda.analyze import compare
        a = np.array([0., 1., 2.])
        self.assertAlmostEqual(compare(a+1, a)["smd"], 1.)
        self.assertAlmostEqual(compare(a+1, a)["ks"], 1/3)
        self.assertIsNone(compare(a*0, a*0)["smd"])

    def test_crossfit_balance(self):
        from eda.analyze import weighted_balance
        x = np.array([[1.], [3.], [2.], [4.]])
        z = np.array([0, 1, 0, 1])
        value = weighted_balance(x, z, np.full(4, .5))
        self.assertAlmostEqual(value["max_abs_smd"], 2*np.sqrt(2))
