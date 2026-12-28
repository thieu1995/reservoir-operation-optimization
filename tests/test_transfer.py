import unittest

import numpy as np

from src.models.problem import Study, load_dez


class TransferTests(unittest.TestCase):
    def test_internal_transfer_and_external_losses(self):
        data = load_dez(60)
        study = Study("transfer", data)
        _, stats, tr = study.evaluate(np.ones(study.dimensions))
        np.testing.assert_allclose(tr["start"] + data.inflow,
                                   tr["end"] + tr["delivery"] + tr["spill"] + tr["loss"] + tr["canal_loss"])
        np.testing.assert_allclose(tr["buyer_inflow"], .3 * data.inflow + .9 * tr["exported"])
        self.assertAlmostEqual(stats["pumping_gwh"], stats["transfer_mcm"] * 9.81 * 40 / 2880)
        self.assertAlmostEqual(tr["exported"].max(), 200.)
        self.assertEqual(study.evaluate(np.zeros(12))[1]["pumping_gwh"], 0.)

    def test_donor_priority(self):
        study = Study("transfer", load_dez(60, evaporation=False, inflow_factor=0.))
        _, _, tr = study.evaluate(np.ones(12))
        self.assertEqual(tr["exported"][1], 0.)
        self.assertGreater(tr["donor_delivery"][1], 0.)
