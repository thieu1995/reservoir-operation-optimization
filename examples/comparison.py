"""Generate the compact, reproducible comparison shown in the README."""
from run import experiment

if __name__ == "__main__":
    # All cases use the same evaluation settings. The score units differ by
    # model, so report each row separately. Five seeds are for illustration.
    # Freeze the original grid so the published tables remain reproducible.
    models = ["supply", "hydro", "tradeoff", "hedging", "robust", "environment", "flood", "cascade"]
    folder = experiment(models=models, algorithms=["DE", "PSO", "GWO", "WOA", "SCA", "GA"], months=[60],
                        seeds=list(range(20, 25)), epochs=30, population=20)
    print("Inspect", folder)
