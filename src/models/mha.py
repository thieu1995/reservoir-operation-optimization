"""Small, explicit registry of MEALPY 3 optimizers used in the experiments."""
from mealpy import DE, GA, GWO, PSO, SCA, WOA, FloatVar

ALGORITHMS = {
    "DE": DE.OriginalDE,
    "PSO": PSO.OriginalPSO,
    "GWO": GWO.OriginalGWO,
    "WOA": WOA.OriginalWOA,
    "SCA": SCA.OriginalSCA,
    "GA": GA.BaseGA,
}


def solve(study, algorithm, seed, epochs, population):
    # Keep the original DE settings. Use MEALPY defaults for other algorithms.
    options = dict(wf=0.85, cr=0.8, strategy=1) if algorithm == "DE" else {}
    optimizer = ALGORITHMS[algorithm](epoch=epochs, pop_size=population, **options)
    problem = {
        "bounds": FloatVar(lb=[0.] * study.dimensions, ub=[1.] * study.dimensions),
        "obj_func": lambda x: study.evaluate(x)[0],
        "minmax": "min", "log_to": None,
    }
    best = optimizer.solve(problem, seed=seed)
    return best.solution, optimizer
