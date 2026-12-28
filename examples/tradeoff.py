"""Approximate the supply–energy trade-off with repeated scalar optimizations."""
import pandas as pd
from run import experiment

if __name__ == "__main__":
    # Include both endpoints to check what each objective can achieve alone.
    # Weights express preferences. Compare raw losses, never scores across weights.
    folder = experiment(models=["tradeoff"], weights=[0., .25, .5, .75, 1.],
                        algorithms=["DE", "PSO"], seeds=[20, 21], epochs=20)
    # This frontier only covers the sampled solutions. Weighted sums may miss
    # non-convex parts even if every scalar problem is solved exactly.
    table = pd.read_csv(folder / "frontier-60.csv")
    print(table[["run", "supply_loss", "hydro_loss", "energy_gwh"]])
