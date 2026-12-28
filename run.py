"""Run a reproducible experiment grid from the repository root."""
import argparse
from datetime import datetime
import hashlib
from importlib.metadata import version
from itertools import product
import json
from pathlib import Path
import platform
import time

import numpy as np
import pandas as pd

from src.models.mha import ALGORITHMS, solve
from src.models.problem import CURVES, DATA, HORIZONS, MODELS, Study, load_dez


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


def experiment(models=("supply",), algorithms=("DE",), months=(60,), seeds=(20,),
               epochs=30, population=20, curve="weed", evaporation=True, inflow_factor=1.,
               output=None):
    if not 1 <= epochs <= 100000 or not 10 <= population <= 10000 or population % 2:
        raise ValueError("Use 1–100000 epochs and an even population of 10–10000")
    for values, choices in [(models, MODELS), (algorithms, ALGORITHMS), (months, HORIZONS),
                            (seeds, range(2**32))]:
        if not values or len(set(values)) != len(values) or any(v not in choices for v in values):
            raise ValueError("Empty, duplicate or invalid experiment values: %s" % (values,))
    if curve not in CURVES:
        raise ValueError("Unknown curve")
    root = Path(output or datetime.now().strftime("results/%Y%m%d-%H%M%S-%f"))
    root.mkdir(parents=True, exist_ok=False)
    metadata = dict(python=platform.python_version(), data_sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
                    versions={p: version(p) for p in ("mealpy", "numpy", "scipy", "pandas", "matplotlib")},
                    models=models, algorithms=algorithms, months=months, seeds=seeds,
                    epochs=epochs, population=population, curve=curve,
                    evaporation=evaporation, inflow_factor=inflow_factor)
    (root / "settings.json").write_text(json.dumps(metadata, indent=2))
    rows = []
    for model, n in product(models, months):
        study = Study(model, load_dez(n, evaporation, inflow_factor), curve)
        for algorithm, seed in product(algorithms, seeds):
            folder = root / f"{model}-{n}-{algorithm}-{seed}"
            result = run_trial(folder, study, algorithm, seed, epochs, population)
            rows.append(dict(model=model, months=n, **result))
            print(folder, f"score={result['score']:.6g}", flush=True)
            pd.DataFrame(rows).to_csv(root / "trials.csv", index=False)

    trials = pd.DataFrame(rows)
    summary = trials.groupby(["model", "months", "algorithm"])["score"].agg(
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
    parser.add_argument("--no-evaporation", dest="evaporation", action="store_false")
    parser.add_argument("--inflow-factor", type=float, default=1.)
    parser.add_argument("--output", help="New directory, defaults to results/<timestamp>")
    experiment(**vars(parser.parse_args()))


if __name__ == "__main__":
    main()
