# Reservoir operation optimization with MEALPY

Run monthly reservoir experiments with Python 3.8+ and [MEALPY 3.1.0+](https://pypi.org/project/mealpy/). This repository contains research scripts, a Dez Reservoir dataset and examples for comparing release schedules and operating rules. Run all commands from the repository root.

Explore **13 formulations, 20 MEALPY optimizers and direct NSGA-II search**. Start with a [single-reservoir example](examples/first_run.py) or jump to [multi-reservoir Pareto experiments](#multi-reservoir-pareto-experiments).

![Example of a seasonal hedging rule showing delivery, spill and end storage over five years](docs/sample/operation-hedging-60-default.png)

## First experiment

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m examples.first_run
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. The [walkthrough](examples/first_run.py) shows how a MEALPY solution becomes a monthly release schedule. It compares PSO against a simple rule that requests the full demand each month.

To save a comparison and generate figures, choose a new output directory.

```bash
python run.py --models supply hydro --months 60 --algorithms DE PSO GWO --seeds 20 21 22 --epochs 30 --population 20 --output results/demo
python report.py results/demo
```

Use `python run.py --help` for all options. The original commands `python script_wsr.py` and `python script_hro.py` run supply and hydropower with the same options. Omit `--output` to create a timestamped directory. Existing experiment directories are protected against accidental overwrites.

## Research questions

| Model | Question | Decision variables for N months | Runnable example |
| --- | --- | --- | --- |
| `supply` | How closely can releases follow demand? | N releases | [benchmark](examples/benchmark.py) |
| `hydro` | How much generation is lost relative to installed capacity? | N releases | [benchmark](examples/benchmark.py) |
| `tradeoff` | Which sampled schedules balance supply and power? | N releases | [tradeoff](examples/tradeoff.py) |
| `hedging` | Can smaller early cuts reduce severe shortages later? | 12 monthly thresholds and a delivery floor | [hedging](examples/hedging.py) |
| `robust` | Can one rule perform well under several drought scenarios? | Same 13 policy parameters | [robust](examples/robust.py) |
| `environment` | How much water remains in the river after diversion? | N releases | [environment](examples/environment.py) |
| `flood` | Can seasonal storage targets reduce large monthly outflows? | 12 monthly targets | [flood](examples/flood.py) |
| `cascade` | How should two reservoirs coordinate power and downstream supply? | 2N releases | [cascade](examples/cascade.py) |
| `epsilon` | How much energy can be produced under a minimum water service commitment? | N releases | [epsilon](examples/epsilon.py) |
| `parallel` | How should two reservoirs share demand and balance reserves? | 24 monthly rule parameters | [parallel](examples/parallel.py) |
| `transfer` | How much pumping energy is needed to relieve shortages in a second basin? | 12 monthly transfer targets | [transfer](examples/transfer.py) |
| `confluence` | Can three reservoirs coordinate supply, generation and high-flow mitigation? | 36 monthly targets | [confluence](examples/confluence.py) |
| `network` | How do travel delays affect supply, power and river flows across four reservoirs? | 4N releases | [network](examples/network.py) |

Run any example as a module, for instance `python -m examples.robust`. The [model notes](docs/models.md) give the equations, assumptions, sources and limitations. The additional scenarios are illustrative research designs. Only the single-reservoir input series comes from the bundled Dez file.

## Design a comparison

- Choose from DE, GA, PSO, GWO, WOA, SCA, JADE, FPA, HHO, MFO, JA, SMA, BBO, SOS, EO, AEO, TLO, AOA, GBO and HS. See the [optimizer registry](src/models/mha.py) and [cost comparison](examples/optimizers.py).
- Combine `--months 60 240 480` with independent optimizer seeds. These horizons overlap. They are unsuitable as independent validation sets.
- Test water availability with `--inflow-factor 0.75` or switch off net surface losses and gains with `--no-evaporation`.
- For `tradeoff`, `environment`, `flood`, `cascade`, `parallel` and `transfer`, `--weights` specifies the supply share. The second loss receives the remaining weight. The default is 0.5.
- For `epsilon`, sweep volumetric reliability targets with `--thresholds 0.6 0.7 0.8`. Check `reliability_gap` before using a schedule.
- For hydropower, check the [three elevation curves](docs/models.md#elevation-and-generation) before comparing scores with earlier studies. The default is `--curve weed`.

```bash
python run.py --models tradeoff --algorithms DE GWO --weights 0 0.25 0.5 0.75 1 --seeds 20 21 22 --output results/preferences
python report.py results/preferences
```

For a larger study, edit the seed list, epochs and population in [comparison.py](examples/comparison.py). Check evaluation counts and computing time. One robust evaluation runs three scenarios. One cascade evaluation simulates two reservoirs. Keep the model, horizon, objective weights, curve and inputs fixed when ranking optimizers.

## Multi-reservoir Pareto experiments

For three objectives, each preference triple gives the weights of supply, generation and either high-flow loss (`confluence`) or environmental shortfall (`network`). The default assigns equal weights. Use one of these approaches or run both in separate folders.

```bash
python run.py --models network --algorithms JADE GWO --preferences 0.6,0.3,0.1 0.2,0.4,0.4 --seeds 20 21 --output results/weighted
python report.py results/weighted

python pareto.py --model network --population 40 --generations 30 --seeds 20 21 --output results/direct
python report.py results/direct
```

[NSGA-II](src/models/nsga2.py) is implemented separately from MEALPY. It uses dominance and crowding distance on the original objectives. It supports the nine multi-objective cases. The direct runner saves final populations in `population.csv`, the pooled feasible front in `pareto.csv`, per-generation counts in `history.csv` and monthly balances for each retained decision. An empty front means the search found no feasible final candidate.

### Compare Pareto sets on the same budget

Run `python -m examples.pareto_comparison` to reproduce the [three-reservoir study](docs/networks.md#matched-budget-comparison). Each method uses 480 search evaluations and returns 30 candidates per seed. The [sample](docs/sample/pareto/comparison.csv) contains five seeds per method. The chart below shows the [pooled NSGA-II front](docs/sample/pareto/pareto.csv). Each colored dot represents a feasible nondominated solution. Color encodes the third objective.

![NSGA-II supply versus hydropower losses colored by monthly high-flow loss](docs/sample/pareto/pareto.png)

For a compatibility check across all cases, run `python -m examples.full_grid`. Its deliberately small budget is intended for testing. See [model assumptions, network diagrams and sources](docs/networks.md) before interpreting results.

## Read the results

| File | Contents |
| --- | --- |
| `settings.json` | Experiment grid, package versions, Git HEAD when available and input SHA-256 |
| `trials.csv` | Each seed's score, optimizer parameters, evaluations, solver time and hydrological metrics |
| `summary.csv` | Count, minimum, median, mean, sample standard deviation and maximum by case and algorithm |
| `<run>/` | Normalized decisions, monthly balance, convergence history and trial metadata |
| `frontier-<months>.csv` | Distinct nondominated feasible outcomes sampled by `tradeoff` |
| `frontier-<model>-<months>.csv` | Other multi-objective cases, with separate frontiers for each model and horizon |
| `validation.csv` | Held-out performance from the hedging and robust examples |
| `report/` | Median and rank tables, paired seed differences for multiple algorithms, PDF and PNG figures |

Lower scores are better **within a case**. Plots show median convergence with the interquartile range and the best run's monthly operation. The paired table uses first score minus second score. A negative difference favors the first algorithm. These are descriptive statistics. Report the full distribution and assess uncertainty before drawing conclusions.

### Example results

[Five-seed comparison](docs/sample/trials.csv) from `python -m examples.comparison` on Python 3.11.15 and MEALPY 3.1.0, using 60 months, 30 epochs and population 20. Each run recorded 620 evaluations. The table shows median scores for selected cases. See [all eight cases](docs/sample/medians.csv), [settings](docs/sample/settings.json), [summary](docs/sample/summary.csv) and [paired differences](docs/sample/paired.csv).

| Case | DE | GA | GWO | PSO | SCA | WOA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supply | 4.123 | 2.796 | 1.993 | 3.819 | 4.389 | 4.579 |
| Hydropower | 19.266 | 17.136 | 16.115 | 18.451 | 18.083 | 19.312 |
| Hedging | 0.968 | 1.036 | 1.024 | 1.052 | 1.157 | 0.979 |
| High flows | 2.335 | 2.492 | 2.265 | 2.138 | 2.712 | 2.279 |

A lower squared loss can hide more frequent shortages. In the [held-out example](docs/sample/holdout/validation.csv), under unscaled flows, the DE hedging rule with seed 20 reduced the worst monthly deficit from 719 to 405 MCM compared with standard operation. The fraction of months fully supplied fell from 81.7% to 39.2%. Inspect both metrics and total deficit when choosing a rule.

## Reproduction and attribution

Run `python -m unittest discover -s tests` for balance, objective, routing, policy and optimizer checks. For reproducible comparisons, archive your code revision, environment, settings and outputs. A seed alone cannot guarantee identical numerical results across environments.

The starting point is Asadieh and Afshar (2019), [Optimization of Water-Supply and Hydropower Reservoir Operation Using the Charged System Search Algorithm](https://doi.org/10.3390/hydrology6010005), [local PDF](docs/hydrology-06-00005.pdf). The original [DE results](src/data/results) and [2022 code](https://github.com/thieu1995/reservoir-operation-optimization/tree/2563373) are preserved for historical comparison. The new scripts change constraint handling and do not reproduce the paper's CSS runs. Cite the reservoir study, [MEALPY](https://github.com/thieu1995/mealpy) and the repository revision you use.

## License

The code is available under the [MIT License](LICENSE). The bundled article is © 2019 its authors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original repository provides no separate license for `Dez_data.mat`. Verify its provenance and reuse terms before redistribution.
