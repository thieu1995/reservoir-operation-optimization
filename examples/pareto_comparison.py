"""Compare final populations for three-reservoir operation at matched search cost."""
import json

import numpy as np
import pandas as pd

from pareto import search
from run import frontier
from src.models.mha import solve
from src.models.problem import OBJECTIVES, Study, load_dez


def hypervolume(points, reference):
    """Dominated volume inside a fixed box for minimization, by slicing each axis."""
    points = np.asarray(points, dtype=float)
    reference = np.asarray(reference, dtype=float)
    if not len(points):
        return 0.
    # A point outside the upper corner adds no volume inside this box.
    points = points[np.all(points < reference, axis=1)]
    if not len(points):
        return 0.
    if len(reference) == 1:
        return reference[0] - points[:, 0].min()
    volume = 0.
    cuts = np.append(np.unique(points[:, 0]), reference[0])
    for start, stop in zip(cuts[:-1], cuts[1:]):
        active = points[points[:, 0] <= start, 1:]
        volume += (stop - start) * hypervolume(active, reference[1:])
    return volume


def compare():
    # One NSGA-II population of 30 versus three MEALPY populations of 10.
    # All methods return 30 final candidates per seed, including duplicates.
    seeds = list(range(20, 25))
    epochs = 15
    preferences = [(.8, .1, .1), (.1, .8, .1), (.1, .1, .8)]
    model = "confluence"
    data = load_dez(60, inflow_factor=1.2)
    keys = list(OBJECTIVES[model])
    reference = np.array([60., 60., 60.])
    root = search(model, seeds=seeds, generations=epochs, population=30, inflow_factor=1.2)
    baseline = pd.read_csv(root / "population.csv", float_precision="round_trip")
    methods = ["NSGA-II", "DE", "GWO", "PSO", "JADE"]
    config = dict(methods=methods, preferences=preferences, reference=reference.tolist(),
                  scalar_population=10, scalar_epochs=epochs)
    (root / "comparison_settings.json").write_text(json.dumps(config, indent=2))
    budget = 30 * (epochs + 1)
    results, candidates = [], []
    for seed in seeds:
        for algorithm in methods:
            if algorithm == "NSGA-II":
                batch = baseline[baseline.seed == seed].copy()
                evaluations = budget
            else:
                rows = []
                evaluations = 0
                for index, pref in enumerate(preferences):
                    study = Study(model, data, preferences=pref)
                    # Distinct populations for each preference, reproducible by seed.
                    run_seed = 100 * seed + index
                    _, optimizer = solve(study, algorithm, run_seed, epochs, 10)
                    evaluations += optimizer.nfe_counter
                    # Replay is outside the search budget for both methods.
                    for agent in optimizer.pop:
                        _, stats, _ = study.evaluate(agent.solution)
                        rows.append(dict(seed=seed, search_seed=run_seed, preference=str(pref),
                                         decision=json.dumps(agent.solution.tolist()), **stats))
                batch = pd.DataFrame(rows)
            if evaluations != budget or len(batch) != 30:
                raise RuntimeError(f"Unmatched budget or population for {algorithm}")
            batch["algorithm"] = algorithm
            candidates.append(batch)
            front = frontier(batch, keys)
            hv = hypervolume(front[keys].to_numpy(), reference)
            results.append(dict(seed=seed, algorithm=algorithm, evaluations=evaluations,
                                points=len(front), volume_fraction=hv / reference.prod()))

    table = pd.DataFrame(results)
    table.to_csv(root / "comparison.csv", index=False)
    pd.concat(candidates, ignore_index=True).to_csv(root / "candidates.csv", index=False)
    print(table.groupby("algorithm").volume_fraction.agg(["min", "median", "max"]))
    return root


if __name__ == "__main__":
    compare()
