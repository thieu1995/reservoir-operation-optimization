"""Contrast preference sweeps and direct Pareto search on a three-dam system."""
from pareto import search
from run import experiment

if __name__ == "__main__":
    # Each row favors one of supply, generation and high-flow mitigation.
    # Run both methods on the same wetter record. The three scalar runs
    # per seed use 3 × 10 individuals versus 30 for a single NSGA-II run.
    inputs = dict(seeds=[20, 21], inflow_factor=1.2)
    experiment(models=["confluence"], algorithms=["DE"], epochs=10, population=10,
               preferences=[(.8, .1, .1), (.1, .8, .1), (.1, .1, .8)], **inputs)
    search(model="confluence", generations=10, population=30, **inputs)
