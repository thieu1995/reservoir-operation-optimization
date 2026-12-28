"""Run with python -m examples.benchmark from the repository root."""
from run import experiment

if __name__ == "__main__":
    # Each optimizer gets a fresh population for every seed and objective.
    # Increase epochs, population and seed count for a full benchmark.
    for evaporation in (True, False):
        experiment(models=["supply", "hydro"], algorithms=["DE", "PSO", "GWO"],
                   months=[60, 240, 480], seeds=[20, 21], epochs=5, population=10,
                   evaporation=evaporation, curve="pdf")
