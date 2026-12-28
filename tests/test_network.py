import unittest

import numpy as np

from src.models.problem import Study, load_dez


class NetworkTests(unittest.TestCase):
    def test_delayed_links_and_transit_balance(self):
        data = load_dez(60, inflow_factor=1.4)
        study = Study("network", data)
        self.assertEqual(study.dimensions, 240)
        score, stats, tr = study.evaluate(np.full(study.dimensions, .25))
        np.testing.assert_allclose(tr["c_inflow"][1:], .2 * data.inflow[1:] +
                                   tr["a_release"][:-1] + tr["a_spill"][:-1])
        self.assertAlmostEqual(tr["d_inflow"][0], .1 * data.inflow[0])
        self.assertEqual(tr["transit_start"][0], 0.)
        np.testing.assert_allclose(tr["start"] + tr["transit_start"] + data.inflow,
                                   tr["end"] + tr["transit_end"] + tr["loss"] +
                                   tr["delivery"] + tr["river"])
        self.assertAlmostEqual(stats["final_transit_mcm"], tr["transit_end"][-1])
        self.assertAlmostEqual(score, (stats["supply_loss"] + stats["hydro_loss"] + stats["eco_loss"]) / 3)
        self.assertAlmostEqual(stats["hydro_loss"], sum(1 - tr["power_mw"] / 2600))
