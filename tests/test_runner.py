import tempfile
import unittest
from pathlib import Path

import pandas as pd

from run import ALGORITHMS, experiment


class RunnerTests(unittest.TestCase):
    def test_grid(self):
        with tempfile.TemporaryDirectory() as tmp:
            kwargs = dict(algorithms=list(ALGORITHMS), epochs=2, population=10)
            def scores(name):
                folder = experiment(output=Path(tmp) / name, **kwargs)
                return pd.read_csv(folder / "trials.csv").score.tolist()
            self.assertEqual(scores("a"), scores("b"))
            with self.assertRaises(FileExistsError):
                scores("a")
