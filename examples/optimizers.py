"""Run every registered MEALPY optimizer and audit its evaluation cost."""
import pandas as pd

from run import ALGORITHMS, experiment

if __name__ == "__main__":
    # Equal epochs can entail different work, especially for multi-stage
    # algorithms. Inspect the evaluation count before comparing final losses.
    folder = experiment(models=["supply", "cascade"], algorithms=list(ALGORITHMS),
                        months=[60], epochs=5, population=10, seeds=[20, 21])
    trials = pd.read_csv(folder / "trials.csv")
    print(trials.groupby(["model", "algorithm"])[["score", "evaluations", "seconds"]].median())
