import unittest

import numpy as np

from src.models.problem import Series, Study


class EnvironmentTests(unittest.TestCase):
    def test_downstream_balance(self):
        data = Series(np.array([100., 5000.]), np.array([200., 200.]), np.zeros(2))
        score, stats, tr = Study("environment", data).evaluate(np.array([.1, .2]))
        np.testing.assert_allclose(tr["delivery"], [70., 200.])
        np.testing.assert_allclose(tr["delivery"] + tr["river"], tr["release"] + tr["spill"])
        self.assertEqual(stats["eco_deficit_mcm"], 0.)
        self.assertAlmostEqual(score, .5 * (.65 ** 2))

    def test_shortfall(self):
        data = Series(np.array([100.]), np.array([200.]), np.zeros(1))
        score, stats, tr = Study("environment", data, weight=0.).evaluate(np.zeros(1))
        self.assertAlmostEqual(score, (.15 ** 2))
        self.assertEqual(stats["eco_reliability"], 0.)
