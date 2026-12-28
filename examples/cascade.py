"""Explore a synthetic two-reservoir system with 2N release decisions."""
from run import experiment

if __name__ == "__main__":
    # The upper and lower plants share the catchment (70/30). Only the lower
    # outlet serves demand. Energy includes generation at both plants.
    # Inspect upper_spill, local_inflow and inflow to follow the routing.
    experiment(models=["cascade"], algorithms=["DE", "PSO", "GWO"],
               months=[60, 240], seeds=[20, 21], epochs=10, population=10,
               weights=[.25, .75])
