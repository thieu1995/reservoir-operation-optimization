"""Compare deficits with the energy required for an inter-basin transfer."""
import pandas as pd
from run import experiment

if __name__ == "__main__":
    # Each coordinate sets the desired canal volume in one month of the year.
    # The donor has priority. Check actual exports and net generation together.
    folder = experiment(models=["transfer"], algorithms=["GWO", "HS", "SMA"],
                        weights=[.5, .9, .99, 1.], epochs=10, population=10, seeds=[20, 21])
    front = pd.read_csv(folder / "frontier-transfer-60.csv")
    print(front[["run", "supply_loss", "pumping_gwh", "net_gwh"]])
