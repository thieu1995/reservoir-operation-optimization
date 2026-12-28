"""Turn one completed experiment into figures and comparison tables."""
import argparse
import json
from itertools import combinations
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from src.models.problem import OBJECTIVES

GROUP = ["model", "months", "setting"]


def save(fig, path):
    for suffix in (".png", ".pdf"):
        fig.savefig(str(path) + suffix, dpi=160, bbox_inches="tight")
    plt.close(fig)


def curves(root, rows, title, path):
    fig, ax = plt.subplots(figsize=(7, 4))
    for algorithm, group in rows.groupby("algorithm"):
        traces = [pd.read_csv(root / run / "history.csv").best for run in group.run]
        q1, median, q3 = np.percentile(traces, [25, 50, 75], axis=0)
        epochs = np.arange(1, len(median) + 1)
        line, = ax.plot(epochs, median, label=algorithm)
        ax.fill_between(epochs, q1, q3, color=line.get_color(), alpha=.12)
    ax.set(title=title, xlabel="Epoch", ylabel="Best score so far · median and IQR")
    ax.legend(frameon=False, ncol=2)
    save(fig, path)


def operation(root, run, path):
    tr = pd.read_csv(root / run / "monthly.csv")
    fig, (water, storage) = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    t = tr.month_index + 1
    water.plot(t, tr.demand, color="#28354b", lw=1.5, label="Demand")
    name = "delivery" if "delivery" in tr else "release"
    water.plot(t, tr[name], color="#007c83", lw=1.5, label=name.title())
    water.bar(t, tr.spill, color="#e5934a", label="Spill")
    water.set(title=run, ylabel="Volume (MCM)")
    storage.plot(t, tr.end, color="#007c83", label="End storage")
    for key in ["upper_end", "target_storage", "dry_end", "pulse_end",
                "a_end", "b_end", "c_end", "d_end", "donor_end", "buyer_end"]:
        if key in tr:
            storage.plot(t, tr[key], "--", label=key.replace("_", " ").title())
    storage.set(xlabel="Month", ylabel="Storage (MCM)")
    for ax in (water, storage):
        ax.legend(loc="upper left", bbox_to_anchor=(1, 1), frameon=False)
        ax.margins(x=.01)
    save(fig, path)


def paired_results(trials):
    """Compare like-for-like runs. Negative differences favor the first optimizer."""
    for keys, rows in trials.groupby(GROUP):
        scores = rows.pivot(index="seed", columns="algorithm", values="score")
        for a, b in combinations(scores.columns, 2):
            delta = (scores[a] - scores[b]).dropna()
            yield dict(zip(GROUP, keys), first=a, second=b, pairs=len(delta),
                       median_difference=delta.median(), wins=(delta < 0).sum(),
                       ties=(delta == 0).sum(), losses=(delta > 0).sum())


def plot_front(out, model, n, subset, front, name):
    x, y, *other = OBJECTIVES[model]
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.scatter(subset[x], subset[y], color="#9dabb8", label="Candidates")
    if other and not front.empty:
        points = ax.scatter(front[x], front[y], c=front[other[0]], label="Feasible nondominated")
        fig.colorbar(points, ax=ax, label=other[0])
    else:
        ax.scatter(front[x], front[y], color="#007c83", label="Feasible nondominated")
    ax.set(title=f"{model.title()} · {n} months", xlabel=x, ylabel=y)
    ax.legend(frameon=False)
    save(fig, out / name)


def report(root):
    out = root / "report"
    out.mkdir(exist_ok=True)
    if (root / "pareto.csv").exists():
        settings = json.loads((root / "settings.json").read_text())
        plot_front(out, settings["model"], settings["months"], pd.read_csv(root / "population.csv"),
                   pd.read_csv(root / "pareto.csv"), "pareto")
        return out

    trials = pd.read_csv(root / "trials.csv")
    # Rank only within one formulation, length and weight. Ties share ranks.
    table = trials.pivot_table(index=GROUP, columns="algorithm", values="score", aggfunc="median")
    table.to_csv(out / "medians.csv")
    table.rank(axis=1).to_csv(out / "ranks.csv")
    if len(table.columns) > 1:
        pd.DataFrame(paired_results(trials)).to_csv(out / "paired.csv", index=False)
    for keys, rows in trials.groupby(GROUP):
        label = "-".join(map(str, keys))
        curves(root, rows, label, out / ("convergence-" + label))
        winner = rows.loc[rows.score.idxmin(), "run"]
        operation(root, winner, out / ("operation-" + label))

    for csv in root.glob("frontier-*.csv"):
        front = pd.read_csv(csv)
        parts = csv.stem.split("-")
        n = int(parts[-1])
        model = parts[1] if len(parts) == 3 else "tradeoff"
        subset = trials[(trials.model == model) & (trials.months == n)]
        plot_front(out, model, n, subset, front, csv.stem)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(report(parser.parse_args().folder))
