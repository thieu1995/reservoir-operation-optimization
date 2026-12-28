"""Generate the compact, reproducible comparison shown in the README."""
from run import ALGORITHMS, MODELS, experiment

if __name__ == "__main__":
    # All cases use the same evaluation settings. The score units differ by
    # model, so report each row separately. Five seeds are for illustration.
    folder = experiment(models=MODELS, algorithms=list(ALGORITHMS), months=[60],
                        seeds=list(range(20, 25)), epochs=30, population=20)
    print("Inspect", folder)
