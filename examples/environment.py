"""Environmental flow downstream of a consumptive diversion."""
from run import experiment

if __name__ == "__main__":
    # Vary supply preference while keeping the same illustrative minimum
    # pass-through (30% of inflow). Inspect river and delivery in monthly.csv.
    # This is a scenario assumption, not a local environmental standard.
    for factor in (1., .7):
        experiment(models=["environment"], weights=[.25, .5, .75], inflow_factor=factor,
                   algorithms=["DE", "GWO"], seeds=[20, 21], epochs=10, population=10)
