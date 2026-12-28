import unittest

import numpy as np
import pandas as pd

from run import experiment, frontier
from src.models.problem import Study, load_dez


class ConfluenceTests(unittest.TestCase):
    def test_routing(self):
        data = load_dez(60, inflow_factor=1.3)
        study = Study("confluence", data, preferences=(0., 0., 1.))
        score, stats, tr = study.evaluate(np.linspace(0, 1, study.dimensions))
        np.testing.assert_allclose(tr["c_inflow"], .2 * data.inflow + tr["a_release"] +
                                   tr["a_spill"] + tr["b_release"] + tr["b_spill"])
        np.testing.assert_allclose(tr["start"] + data.inflow, tr["end"] + tr["loss"] + tr["outflow"])
        self.assertAlmostEqual(score, sum((tr["excess"] / 900)**2))

    def test_three_objectives(self):
        df = pd.DataFrame(dict(a=[0, 1, 2, 1], b=[0, 1, 2, 1], c=[1, 0, 2, 0], below_min_mcm=0.))
        self.assertEqual(frontier(df, ("a", "b", "c")).index.tolist(), [0, 1])
        self.assertTrue(frontier(df.iloc[:0], ("a", "b", "c")).empty)
        with self.assertRaises(ValueError):
            experiment(models=["confluence"], preferences=[(.2, .5, .2)])
