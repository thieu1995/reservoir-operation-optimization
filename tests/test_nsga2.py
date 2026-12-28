import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from pareto import search
from src.models.nsga2 import optimize, rank_and_crowding


class ParetoTests(unittest.TestCase):
    def test_feasible_first_and_crowding(self):
        values = np.array([[0, 0], [1, 3], [2, 2], [3, 1], [4, 4], [4, 4]])
        rank, distance = rank_and_crowding(values, np.array([1., 0, 0, 0, 0, 0]))
        np.testing.assert_array_equal(rank, [2, 0, 0, 0, 1, 1])
        self.assertEqual(distance[2], 2.)
        self.assertTrue(np.isinf(distance[1]))

    def test_replay_and_bounds(self):
        def evaluate(x):
            return [x.sum(), (1-x).sum()], 0.
        args = evaluate, 3, 20, 5, 11
        x, values, _, sizes = optimize(*args)
        np.testing.assert_array_equal(x, optimize(*args)[0])
        self.assertTrue(np.all((x >= 0.) & (x <= 1.)))
        np.testing.assert_allclose(values[:, 0], x.sum(axis=1))
        self.assertEqual(len(sizes), 6)

    def test_empty_when_infeasible(self):
        with TemporaryDirectory() as tmp:
            root = search(model="epsilon", min_reliability=1., population=5, generations=1,
                          inflow_factor=0., output=Path(tmp) / "test")
            self.assertTrue(pd.read_csv(root / "pareto.csv").empty)
            self.assertEqual(pd.read_csv(root / "history.csv").evaluations.iloc[-1], 10)
