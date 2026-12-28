import unittest

import numpy as np

from src.models.problem import Study, hedging_rule, load_dez


class HedgingTests(unittest.TestCase):
    def test_split(self):
        full, train = load_dez(480), load_dez(240)
        for key in ("inflow", "demand", "loss_mm"):
            np.testing.assert_array_equal(getattr(full, key)[:240], getattr(train, key))

    def test_standard_and_rationing(self):
        data = load_dez(60)
        rule = hedging_rule(data, np.zeros(13))
        self.assertEqual(rule(0, 0), data.demand[0])
        x = np.zeros(13)
        x[0] = 1.
        rule = hedging_rule(data, x)
        self.assertEqual(rule(0, 1255.), data.demand[0] / 2)
        self.assertEqual(rule(1, 1255.), data.demand[1])
        self.assertEqual(rule(12, 1255.), data.demand[12] / 2)
        self.assertEqual(Study("hedging", data).dimensions, 13)
