import unittest

import numpy as np

from src.models.problem import Study, load_dez


class CascadeTests(unittest.TestCase):
    def test_system_balance_and_energy(self):
        data = load_dez(60)
        study = Study("cascade", data)
        x = np.linspace(0., 1., study.dimensions)
        score, stats, tr = study.evaluate(x)
        self.assertEqual(len(x), 120)
        self.assertGreater(tr["upper_spill"].sum(), 0.)
        np.testing.assert_allclose(
            tr["start"] + tr["upper_start"] + data.inflow,
            tr["end"] + tr["upper_end"] + tr["loss"] + tr["upper_loss"] + tr["release"] + tr["spill"])
        total_power = tr["power_mw"] + tr["upper_power_mw"]
        self.assertAlmostEqual(stats["energy_gwh"], total_power.sum() * .417 * .72)
        self.assertAlmostEqual(stats["hydro_loss"], sum(1 - total_power / 1300))
