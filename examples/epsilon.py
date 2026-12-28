"""Find high-energy schedules under alternative minimum service commitments."""
import pandas as pd
from run import experiment

if __name__ == "__main__":
    # Each threshold is a fraction of total demand, not a fraction of months.
    # An empty frontier means no feasible point was found within this budget.
    folder = experiment(models=["epsilon"], thresholds=[.6, .7, .8, .9],
                        algorithms=["JADE", "GWO"], seeds=[20, 21], epochs=12, population=10)
    table = pd.read_csv(folder / "trials.csv")
    print(table[["run", "volume_reliability", "reliability_gap", "energy_gwh"]])
