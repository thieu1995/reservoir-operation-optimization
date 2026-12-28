import unittest

import numpy as np

from src.models.problem import HORIZONS, Series, Study, load_dez, simulate


class BaselineTests(unittest.TestCase):
    def test_curve_and_flow_conversion(self):
        data = Series(np.array([100.]), np.ones(1), np.zeros(1))
        elevation = 249.833 + .05872 * 1430 - 1.73e-5 * 1430**2 + 1.526e-9 * 1430**3
        expected = 9.81 * .9 * (100 / 2.592) * (elevation - 172) / 417
        self.assertAlmostEqual(simulate(data, [100.])["power_mw"][0], expected)

    def test_evaporation_below_reserve(self):
        data = Series(np.zeros(1), np.ones(1), np.array([100.]), initial=830.)
        score, stats, tr = Study("supply", data).evaluate(np.ones(1))
        self.assertEqual(tr["release"][0], 0.)
        self.assertAlmostEqual(stats["below_min_mcm"], .1 * (11.291 + .0157 * 830))
        self.assertGreater(score, 1.)

    def test_balance(self):
        for n in HORIZONS:
            data = load_dez(n)
            tr = simulate(data, np.resize([0., 1000.], n))
            np.testing.assert_allclose(tr["start"] + data.inflow - tr["loss"],
                                       tr["end"] + tr["release"] + tr["spill"])
            self.assertTrue(np.all(tr["end"] >= data.minimum - 1e-8))
            self.assertTrue(np.all(tr["end"] <= data.maximum))
            self.assertTrue(np.all((tr["power_mw"] >= 0) & (tr["power_mw"] <= 650)))
            self.assertLess(tr["loss"].min(), 0)

    def test_repair_and_spill(self):
        data = Series(np.array([0., 3000.]), np.ones(2), np.zeros(2))
        tr = simulate(data, [1000., 0.])
        np.testing.assert_allclose(tr["release"], [600., 0.])
        np.testing.assert_allclose(tr["spill"], [0., 490.])
        self.assertEqual(tr["power_mw"][1], 0.)

    def test_no_release(self):
        data = load_dez(60, evaporation=False)
        self.assertEqual(Study("hydro", data).evaluate(np.zeros(60))[0], 60)
        score, stats, tr = Study("supply", data).evaluate(np.zeros(60))
        self.assertAlmostEqual(score, sum((data.demand / 831.1)**2))
        self.assertEqual(stats["reliability"], 0.)
        self.assertEqual(tr["loss"].sum(), 0.)
