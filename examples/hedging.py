"""Learn on the first 20 years, then freeze each rule for the next 20 years."""
from dataclasses import replace

import numpy as np
import pandas as pd

from run import experiment
from src.models.problem import Study, load_dez


def validate(folder):
    # The 240-month data are the first half of the 480-month record.
    # Reset initial storage equally for all policies at the split.
    full = load_dez(480)
    test = replace(full, inflow=full.inflow[240:], demand=full.demand[240:],
                   loss_mm=full.loss_mm[240:])
    # All thresholds zero implements standard operation (meet demand if possible).
    policies = {"standard": np.zeros(13)}
    for run in pd.read_csv(folder / "trials.csv").run:
        policies[run] = pd.read_csv(folder / run / "decision.csv").x.to_numpy()

    rows = []
    for factor in (1., .8, .6):
        # Stress only the validation period. No retuning on these flows.
        study = Study("hedging", replace(test, inflow=test.inflow * factor))
        for name, x in policies.items():
            score, stats, _ = study.evaluate(x)
            rows.append(dict(policy=name, factor=factor, score=score, **stats))
    pd.DataFrame(rows).to_csv(folder / "validation.csv", index=False)


if __name__ == "__main__":
    results = experiment(models=["hedging"], months=[240], algorithms=["DE", "PSO"],
                         seeds=[20, 21], epochs=15, population=10)
    validate(results)
