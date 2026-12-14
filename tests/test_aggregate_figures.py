import unittest

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from policy.figures import axes_range, fmt, intro


class PlotTests(unittest.TestCase):
    def test_bounds_show_zero_and_negative_values(self):
        for x in ([-1, -2], [1, 3], [-3, 4], [0., 0.]):
            low, high = axes_range(np.array(x))
            self.assertLess(low, min(0, min(x)))
            self.assertGreater(high, max(0, max(x)))

    def test_signed_localized_labels(self):
        self.assertEqual(fmt(-2.436), "−2,44")
        self.assertEqual(fmt(3.), "+3,00")
        self.assertEqual(fmt(0.), "0,00")
        fig = intro(10, "Title", "Comment", "Details")
        fig.canvas.draw()
        self.assertTrue(any("10" in t.get_text() for t in fig.texts))
        plt.close(fig)
