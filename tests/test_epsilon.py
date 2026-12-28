import unittest

import numpy as np
import pandas as pd

from run import frontier
from src.models.problem import OBJECTIVES, Series, Study


class EpsilonTests(unittest.TestCase):
    def test_feasibility_and_filter(self):
        data = Series(np.array([100.]), np.array([100.]), np.zeros(1))
        study = Study("epsilon", data, min_reliability=.8)
        bad, first, _ = study.evaluate(np.array([.07]))
        good, second, _ = study.evaluate(np.array([.08]))
        self.assertAlmostEqual(first["reliability_gap"], .1)
        self.assertLess(good, bad)
        # Even a nondominated outcome cannot enter the archive if infeasible.
        first["hydro_loss"] = 0.
        table = pd.DataFrame([first, second])
        self.assertEqual(frontier(table, OBJECTIVES["epsilon"]).index.tolist(), [1])
