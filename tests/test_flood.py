import unittest

import numpy as np

from src.models.problem import Series, Study


class FloodTests(unittest.TestCase):
    def test_outlet_and_spill(self):
        data = Series(np.array([4000.]), np.ones(1), np.zeros(1))
        study = Study("flood", data, weight=0.)
        score, stats, tr = study.evaluate(np.zeros(12))
        self.assertEqual(study.dimensions, 12)
        self.assertEqual(tr["release"][0], 1000.)
        self.assertEqual(tr["spill"][0], 1090.)
        self.assertEqual(stats["high_flow_mcm"], 1190.)
        self.assertAlmostEqual(score, (1190. / 900.) ** 2)
