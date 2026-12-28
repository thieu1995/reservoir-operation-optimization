"""Run a reproducible experiment grid from the repository root."""
import argparse
from datetime import datetime
import hashlib
from importlib.metadata import version
from itertools import product
import json
from pathlib import Path
import platform
import subprocess
import time

import numpy as np
import pandas as pd

from src.models.mha import ALGORITHMS, solve
from src.models.problem import (CURVES, DATA, HORIZONS, MODELS, OBJECTIVES, THREE_OBJECTIVES,
                                WEIGHTED, Study, load_dez)


def revision():
    """Keep downloaded source archives usable even when Git is unavailable."""
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent,
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def provenance():
    return dict(python=platform.python_version(), git_head=revision(),
                data_sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
                versions={p: version(p) for p in ("mealpy", "numpy", "scipy", "pandas", "matplotlib")})


def run_trial(folder, study, algorithm, seed, epochs, population):
    folder.mkdir()
    start = time.perf_counter()
    x, optimizer = solve(study, algorithm, seed, epochs, population)
    seconds = time.perf_counter() - start
    # Replay the winning decision. The last evaluated candidate may have lost.
    score, stats, trace = study.evaluate(x)
    history = optimizer.history.list_global_best_fit
    if not np.isfinite(score) or not np.isclose(score, history[-1]):
        raise RuntimeError("The saved decision did not reproduce the best score")
    pd.DataFrame(trace).to_csv(folder / "monthly.csv", index_label="month_index")
    pd.DataFrame({"best": history}, index=range(1, len(history)+1)).to_csv(
        folder / "history.csv", index_label="epoch")
    np.savetxt(folder / "decision.csv", x, header="x", comments="")
    return dict(run=folder.name, algorithm=algorithm, seed=seed, score=score,
                evaluations=optimizer.nfe_counter, seconds=seconds,
                optimizer=type(optimizer).__name__, parameters=json.dumps(optimizer.get_parameters()),
                **stats)


def frontier(trials, objectives=OBJECTIVES["tradeoff"]):
    """Keep distinct nondominated feasible outcomes for a single horizon."""
    feasible = trials[trials.below_min_mcm <= 1e-8]
    if "reliability_gap" in feasible:
        feasible = feasible[feasible.reliability_gap.fillna(0.) <= 1e-10]
    if len(objectives) > 2:
        # A point can survive in three dimensions even when its projection
        # onto supply and energy is dominated. Compare every coordinate.
        unique = feasible.drop_duplicates(list(objectives))
        values = unique[list(objectives)].to_numpy()
        keep = [not np.any(np.all(values <= p, axis=1) & np.any(values < p, axis=1)) for p in values]
        return unique.loc[keep].sort_values(list(objectives))
    first, second = objectives
    ordered = feasible.sort_values([first, second])
    # In ascending first loss order only a strict improvement in the second survives.
    previous = ordered[second].astype(float).cummin().shift(fill_value=np.inf)
    return ordered[ordered[second] < previous]


def settings(model, weights, thresholds, preferences):
    if model in THREE_OBJECTIVES:
        for pref in preferences:
            yield "p" + "_".join(map(str, pref)), dict(preferences=pref)
    elif model == "epsilon":
        for r in thresholds:
            yield f"r{r}", dict(min_reliability=r)
    elif model in WEIGHTED:
        for w in weights:
            yield f"w{w}", dict(weight=w)
    else:
        yield "default", {}


def experiment(models=("supply",), algorithms=("DE",), months=(60,), seeds=(20,),
               epochs=30, population=20, curve="weed", evaporation=True, inflow_factor=1.,
               output=None, weights=(0.5,), thresholds=(0.75,), preferences=((1/3, 1/3, 1/3),)):
    preferences = [tuple(map(float, p)) for p in preferences]
    if not preferences or len(set(preferences)) != len(preferences) or any(
            len(p) != 3 or min(p) < 0 or abs(sum(p) - 1) > 1e-9 or not np.isfinite(p).all()
            for p in preferences):
        raise ValueError("Provide unique triples of nonnegative weights summing to one")
    if not thresholds or len(set(thresholds)) != len(thresholds) or not all(0 <= r <= 1 for r in thresholds):
        raise ValueError("Reliability thresholds must be unique and in [0, 1]")
    if not weights or len(set(weights)) != len(weights) or not all(0 <= w <= 1 for w in weights):
        raise ValueError("Supply weights must be unique and in [0, 1]")
    if not 1 <= epochs <= 100000 or not 10 <= population <= 10000:
        raise ValueError("Use 1–100000 epochs and a population of 10–10000")
    if not np.isfinite(inflow_factor) or inflow_factor < 0:
        raise ValueError("Inflow factor must be finite and nonnegative")
    for values, choices in [(models, MODELS), (algorithms, ALGORITHMS), (months, HORIZONS),
                            (seeds, range(2**32))]:
        if not values or len(set(values)) != len(values) or any(v not in choices for v in values):
            raise ValueError("Empty, duplicate or invalid experiment values: %s" % (values,))
    if curve not in CURVES:
        raise ValueError("Unknown curve")
    root = Path(output or datetime.now().strftime("results/%Y%m%d-%H%M%S-%f"))
    root.mkdir(parents=True, exist_ok=False)
    metadata = dict(**provenance(),
                    models=models, algorithms=algorithms, months=months, seeds=seeds,
                    epochs=epochs, population=population, curve=curve,
                    evaporation=evaporation, inflow_factor=inflow_factor, weights=weights,
                    thresholds=thresholds, preferences=preferences)
    (root / "settings.json").write_text(json.dumps(metadata, indent=2))
    rows = []
    for model, n in product(models, months):
        data = load_dez(n, evaporation, inflow_factor)
        grid = settings(model, weights, thresholds, preferences)
        for (setting, options), algorithm, seed in product(grid, algorithms, seeds):
            study = Study(model, data, curve, **options)
            folder = root / f"{model}-{n}-{setting}-{algorithm}-{seed}"
            result = run_trial(folder, study, algorithm, seed, epochs, population)
            rows.append(dict(model=model, months=n, setting=setting, **result))
            print(folder, f"score={result['score']:.6g}", flush=True)
            # Keep completed trials recoverable if a long campaign is interrupted.
            with (folder / "trial.json").open("w") as stream:
                json.dump(rows[-1], stream, default=float, indent=2)

    trials = pd.DataFrame(rows)
    trials.to_csv(root / "trials.csv", index=False)
    for (model, n), subset in trials.groupby(["model", "months"]):
        if model in OBJECTIVES:
            tag = str(n) if model == "tradeoff" else f"{model}-{n}"
            frontier(subset, OBJECTIVES[model]).to_csv(root / f"frontier-{tag}.csv", index=False)
    summary = trials.groupby(["model", "months", "setting", "algorithm"])["score"].agg(
        ["count", "min", "median", "mean", "std", "max"])
    summary.to_csv(root / "summary.csv")
    return root


def main(default_models=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", choices=MODELS, default=default_models or ["supply"])
    parser.add_argument("--algorithms", nargs="+", choices=ALGORITHMS, default=["DE"])
    parser.add_argument("--months", nargs="+", type=int, choices=HORIZONS, default=[60])
    parser.add_argument("--seeds", nargs="+", type=int, default=[20])
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--population", type=int, default=20)
    parser.add_argument("--curve", choices=CURVES, default="weed")
    parser.add_argument("--thresholds", nargs="+", type=float, default=[0.75],
                        help="Minimum volumetric reliabilities for epsilon.")
    parser.add_argument("--preferences", nargs="+", type=lambda s: tuple(map(float, s.split(","))),
                        default=[(1/3, 1/3, 1/3)], help="Three weights, e.g. 0.6,0.3,0.1")
    parser.add_argument("--weights", nargs="+", type=float, default=[0.5],
                        help="Supply weights for " + ", ".join(WEIGHTED))
    parser.add_argument("--no-evaporation", dest="evaporation", action="store_false")
    parser.add_argument("--inflow-factor", type=float, default=1.)
    parser.add_argument("--output", help="New directory, defaults to results/<timestamp>")
    experiment(**vars(parser.parse_args()))


if __name__ == "__main__":
    main()
