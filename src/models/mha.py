"""Explicit registry of MEALPY 3 optimizers used in the experiments."""
from mealpy import (AEO, AOA, BBO, DE, EO, FPA, GA, GBO, GWO, HHO, HS, JA,
                    MFO, PSO, SCA, SMA, SOS, TLO, WOA, FloatVar)

ALGORITHMS = {
    "DE": DE.OriginalDE,
    "PSO": PSO.OriginalPSO,
    "GWO": GWO.OriginalGWO,
    "WOA": WOA.OriginalWOA,
    "SCA": SCA.OriginalSCA,
    "GA": GA.BaseGA,
    # Adaptive differential evolution and flower pollination
    "JADE": DE.JADE,
    "FPA": FPA.OriginalFPA,
    # Swarm and population-based methods
    "HHO": HHO.OriginalHHO,
    "MFO": MFO.OriginalMFO,
    "JA": JA.OriginalJA,
    "SMA": SMA.OriginalSMA,
    "BBO": BBO.OriginalBBO,
    "SOS": SOS.OriginalSOS,
    # Physics, systems, teaching, mathematics and music
    "EO": EO.OriginalEO,
    "AEO": AEO.OriginalAEO,
    "TLO": TLO.OriginalTLO,
    "AOA": AOA.OriginalAOA,
    "GBO": GBO.OriginalGBO,
    "HS": HS.OriginalHS,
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
