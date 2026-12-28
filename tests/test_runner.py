import tempfile
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from run import ALGORITHMS, experiment
from report import paired_results


class RunnerTests(unittest.TestCase):
    def test_original_entry_points(self):
        # Regression for #1. Both scripts must build a MEALPY 3 problem and
        # complete a solve using the new bounds and Agent interfaces.
        with tempfile.TemporaryDirectory() as tmp:
            for script, model in [("script_wsr", "supply"), ("script_hro", "hydro")]:
                folder = Path(tmp) / model
                args = [script, "--epochs", "1", "--population", "10", "--output", str(folder)]
                with patch("sys.argv", args):
                    runpy.run_module(script, run_name="__main__")
                trial = pd.read_csv(folder / "trials.csv").iloc[0]
                self.assertEqual(trial.model, model)
                self.assertEqual(trial.evaluations, 20)

    def test_paired_results(self):
        rows = pd.DataFrame(dict(model="hydro", months=60, setting="default",
                                 algorithm=["DE", "DE", "GA", "GA"],
                                 seed=[1, 2, 2, 1], score=[0., 1., 1., 4.]))
        result, = paired_results(rows)
        self.assertEqual(result["median_difference"], -2.)
        self.assertEqual((result["wins"], result["ties"]), (1, 1))

    def test_invalid_grid(self):
        for opts in (dict(weights=[1.1]), dict(seeds=[2, 2]), dict(inflow_factor=-1)):
            with self.assertRaises(ValueError):
                experiment(**opts)

    def test_grid(self):
        with tempfile.TemporaryDirectory() as tmp:
            kwargs = dict(algorithms=list(ALGORITHMS), epochs=2, population=10)
            def scores(name):
                folder = experiment(output=Path(tmp) / name, **kwargs)
                return pd.read_csv(folder / "trials.csv").score.tolist()
            self.assertEqual(scores("a"), scores("b"))
            with self.assertRaises(FileExistsError):
                scores("a")
