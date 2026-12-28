"""Learn seasonal target storage under a wetter inflow scenario."""
from run import experiment

if __name__ == "__main__":
    # Each candidate has 12 end-of-month targets, repeated across years.
    # A lower supply weight prioritizes limiting large monthly outflows.
    # Compare high_flow_mcm, high_flow_months and deficit_mcm together.
    experiment(models=["flood"], months=[240], weights=[.1, .5, .9],
               algorithms=["PSO", "WOA"], inflow_factor=1.2,
               seeds=[20, 21], epochs=10, population=10)
