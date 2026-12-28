import unittest

import numpy as np

from src.models.problem import Study, load_dez


class RobustTests(unittest.TestCase):
    def test_scenarios(self):
        data = load_dez(60)
        x = np.full(13, .5)
        score, stats, tr = Study("robust", data).evaluate(x)
        nominal = Study("hedging", data).evaluate(x)[0]
        dry = Study("hedging", load_dez(60, inflow_factor=.75)).evaluate(x)[0]
        scores = [nominal, dry, stats["pulse_score"]]
        self.assertAlmostEqual(score, .5 * (np.mean(scores) + max(scores)))
        np.testing.assert_array_equal(tr["release"][:12], tr["pulse_release"][:12])
        np.testing.assert_array_equal(tr["pulse_inflow"][12:36], data.inflow[12:36] / 2)
