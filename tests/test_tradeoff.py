import unittest

import numpy as np
import pandas as pd

from run import frontier
from src.models.problem import Study, load_dez


class TradeoffTests(unittest.TestCase):
    def test_endpoints(self):
        data = load_dez(60)
        x = np.linspace(0, 1, 60)
        for w, model in enumerate(["hydro", "supply"]):
            self.assertEqual(Study("tradeoff", data, weight=w).evaluate(x)[0],
                             Study(model, data).evaluate(x)[0])

    def test_dominance_with_ties(self):
        table = pd.DataFrame(dict(supply_loss=[2, 1, 1, 2, 3, 0],
                                  hydro_loss=[2, 3, 4, 2, 2, 0],
                                  below_min_mcm=[0, 0, 0, 0, 0, 1]))
        self.assertEqual(frontier(table).index.tolist(), [1, 0])
