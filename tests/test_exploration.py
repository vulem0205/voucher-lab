import unittest

import numpy as np


class ExplorationTests(unittest.TestCase):
    def test_components_use_absolute_correlation(self):
        from eda.explore import components
        r = np.array([[1, -.99, .03], [-.99, 1, 0], [.03, 0, 1]])
        self.assertEqual(components(r, ["a", "b", "c"], .99), [["a","b"], ["c"]])

    def test_opposing_signs_do_not_count_as_stable(self):
        from eda.explore import stable_strength
        x = np.array([-.999, .998, .995])
        y = np.array([.999, .997, .996])
        np.testing.assert_allclose(stable_strength(x, y), [0, .997, .995])
