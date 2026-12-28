"""Explore the price of keeping two parallel reservoirs equally full."""
import pandas as pd
from run import experiment

if __name__ == "__main__":
    # Vary preference for supply versus balancing remaining active storage.
    # Inspect a_end, b_end and fill_gap for the two individual trajectories.
    folder = experiment(models=["parallel"], algorithms=["JADE", "EO", "PSO"],
                        weights=[.2, .5, .8], seeds=[20, 21], epochs=8, population=10)
    print(pd.read_csv(folder / "frontier-parallel-60.csv")[["run", "supply_loss", "balance_loss"]])
