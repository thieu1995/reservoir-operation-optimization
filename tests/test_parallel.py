import unittest

import numpy as np

from src.models.problem import Study, load_dez


class ParallelTests(unittest.TestCase):
    def test_allocations_and_totals(self):
        data = load_dez(60)
        study = Study("parallel", data, weight=0.)
        x = np.full(study.dimensions, .5)
        score, stats, tr = study.evaluate(x)
        np.testing.assert_allclose(tr["requested"], .5 * data.demand)
        np.testing.assert_allclose(tr["b_requested"], .25 * data.demand)
        np.testing.assert_allclose(tr["start"] + data.inflow,
                                   tr["end"] + tr["delivery"] + tr["spill"] + tr["loss"])
        self.assertAlmostEqual(score, sum(((tr["a_end"] - tr["b_end"]) / 2510)**2))
        self.assertTrue(np.all(tr["delivery"] <= data.demand))
        self.assertAlmostEqual(stats["hydro_loss"], sum(1 - tr["power_mw"] / 1300))
