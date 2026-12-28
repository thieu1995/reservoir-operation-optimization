"""Walk through MEALPY's interface without the experiment runner."""
import numpy as np
from mealpy import FloatVar, PSO

from src.models.problem import Study, load_dez


if __name__ == "__main__":
    # Each coordinate is the requested fraction of the 1,000 MCM outlet limit.
    data = load_dez(60)
    study = Study("supply", data)
    n = study.dimensions

    def objective(x):
        # MEALPY only needs the scalar loss. The simulator also returns
        # diagnostics and a complete monthly water balance for later analysis.
        score, _, _ = study.evaluate(x)
        return score

    problem = {
        "bounds": FloatVar(lb=[0.] * n, ub=[1.] * n),
        "obj_func": objective,
        "minmax": "min",
        "log_to": None,
    }
    # Try 30 epochs as well. A small budget can lose to standard operation.
    optimizer = PSO.OriginalPSO(epoch=250, pop_size=20)
    best = optimizer.solve(problem, seed=20)
    score, stats, trace = study.evaluate(best.solution)
    print("Optimized schedule", score)
    print("First three actual releases (MCM)", trace["release"][:3])
    print("Volumetric reliability", stats["volume_reliability"])

    # Check a simple reference before attributing value to an optimizer.
    # Request demand immediately, subject to the same storage and outlet limits.
    standard = data.demand / data.outlet
    reference = objective(standard)
    print("Standard operation", reference)
    print("Improvement over reference", reference - score)
    assert np.isclose(score, best.target.fitness)
