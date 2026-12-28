"""Compare single-record and scenario-based training on exactly the same holdout."""
from examples.hedging import validate
from run import experiment

if __name__ == "__main__":
    # Each robust evaluation performs three simulations. Report the extra work
    # alongside evaluation counts and compare validation scores on common flows.
    folder = experiment(models=["hedging", "robust"], months=[240],
                        algorithms=["DE", "GWO"], seeds=[20, 21], epochs=10, population=10)
    validate(folder)
