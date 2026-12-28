"""Check every optimizer and study on a small, deliberately inexpensive grid."""
from pareto import search
from run import ALGORITHMS, MODELS, OBJECTIVES, experiment

if __name__ == "__main__":
    # This is a compatibility check. Equal epochs give different costs.
    root = experiment(models=MODELS, algorithms=list(ALGORITHMS), seeds=[20, 21],
                      epochs=5, population=10)
    # Use one folder per vector problem to keep different frontiers separate.
    for model in OBJECTIVES:
        search(model=model, seeds=[20, 21], generations=5, population=10, output=root / model)
