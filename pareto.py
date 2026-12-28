"""Direct Pareto search on the same reservoir models as run.py."""
import argparse
from datetime import datetime
import json
from pathlib import Path

import numpy as np
import pandas as pd

from run import frontier, revision
from src.models.nsga2 import optimize
from src.models.problem import CURVES, HORIZONS, OBJECTIVES, Study, load_dez


def search(model="tradeoff", months=60, seeds=(20,), generations=30, population=40,
           curve="weed", inflow_factor=1., evaporation=True, min_reliability=.75, output=None):
    if not seeds or len(set(seeds)) != len(seeds) or min(seeds) < 0:
        raise ValueError("Use distinct nonnegative seeds")
    if population < 4 or generations < 1 or not 0 <= min_reliability <= 1:
        raise ValueError("Use at least four individuals, one generation and a threshold in [0,1]")
    data = load_dez(months, evaporation, inflow_factor)
    study = Study(model, data, curve, min_reliability=min_reliability)
    objectives = OBJECTIVES[model]

    def evaluate(x):
        # Ignore the scalar MEALPY score. Rank the original objective vector.
        _, metrics, _ = study.evaluate(x)
        storage_gap = metrics["below_min_mcm"]
        service_gap = metrics.get("reliability_gap", 0.)
        violation = (storage_gap / data.minimum if storage_gap > 1e-8 else 0.)
        if service_gap > 1e-10:
            violation += service_gap
        return [metrics[key] for key in objectives], violation

    root = Path(output or datetime.now().strftime("results/pareto-%Y%m%d-%H%M%S-%f"))
    root.mkdir(exist_ok=False, parents=True)
    settings = dict(algorithm="NSGA-II", model=model, months=months, seeds=seeds,
                    population=population, generations=generations, curve=curve,
                    inflow_factor=inflow_factor, evaporation=evaporation, objectives=objectives,
                    min_reliability=min_reliability, git_head=revision(), numpy=np.__version__)
    (root / "settings.json").write_text(json.dumps(settings, indent=2))
    rows, histories = [], []
    for seed in seeds:
        decisions, losses, violations, history = optimize(
            evaluate, study.dimensions, seed, generations, population)
        for generation, size in enumerate(history):
            histories.append(dict(seed=seed, generation=generation, feasible_rank_zero=size,
                                  evaluations=(generation + 1) * population))
        for i, (x, expected, gap) in enumerate(zip(decisions, losses, violations)):
            _, stats, _ = study.evaluate(x)
            np.testing.assert_allclose([stats[key] for key in objectives], expected)
            rows.append(dict(seed=seed, member=i, violation=gap, **stats, decision=json.dumps(x.tolist())))

    final = pd.DataFrame(rows)
    final.to_csv(root / "population.csv", index=False)
    pd.DataFrame(histories).to_csv(root / "history.csv", index=False)
    # Pool only final populations. A seed-specific front can also be extracted
    # by applying frontier() to one seed's rows from population.csv.
    front = frontier(final, objectives)
    front.to_csv(root / "pareto.csv", index=False)
    for row in front.itertuples():
        _, _, trace = study.evaluate(np.array(json.loads(row.decision)))
        pd.DataFrame(trace).to_csv(root / f"monthly-{row.seed}-{row.member}.csv", index_label="month_index")
    print(root, len(front), "distinct feasible nondominated outcomes")
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=OBJECTIVES, default="tradeoff")
    parser.add_argument("--months", type=int, choices=HORIZONS, default=60)
    parser.add_argument("--seeds", nargs="+", type=int, default=[20])
    parser.add_argument("--generations", type=int, default=30)
    parser.add_argument("--population", type=int, default=40)
    parser.add_argument("--curve", choices=CURVES, default="weed")
    parser.add_argument("--inflow-factor", type=float, default=1.)
    parser.add_argument("--min-reliability", type=float, default=.75)
    parser.add_argument("--no-evaporation", dest="evaporation", action="store_false")
    parser.add_argument("--output")
    search(**vars(parser.parse_args()))
