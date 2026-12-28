"""Look for trade-offs between diversion, energy and downstream river flows."""
import pandas as pd
from pareto import search

if __name__ == "__main__":
    # Four reservoirs, 60 months and 240 decisions. NSGA-II searches directly
    # in the three objectives, without assuming weights before the run.
    root = search(model="network", generations=15, population=24, seeds=[20, 21])
    front = pd.read_csv(root / "pareto.csv")
    # Include channel storage in any end-of-horizon comparison.
    print(front[["seed", "member", "deficit_mcm", "energy_gwh", "eco_deficit_mcm",
                 "final_mcm", "final_transit_mcm"]].head())
