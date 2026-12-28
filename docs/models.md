# Reservoir models and interpretation

[Back to the experiments](../README.md) · [Water balance](../src/models/water.py) · [Objectives](../src/models/problem.py) · [New network models and Pareto experiments](networks.md)

## Monthly balance

[Asadieh and Afshar (2019)](https://doi.org/10.3390/hydrology6010005) give the supply and power objectives in equations 10–19 and the case parameters in section 3.2. The [bundled file](../src/data/Dez_data.mat) contains 60, 240 and 480 monthly values each for inflow, demand and net surface loss depth. The shorter records start at the same time as the longer record. Month 1 denotes the first sample, with no assumed calendar date.

Let S denote opening storage, I inflow, E net surface loss in mm, R controlled release and Q overflow. Volumes are in million cubic metres (MCM). Storage starts at 1,430 MCM, with an operating range of 830–3,340 MCM. Each month uses the following calculations.

```text
area in km²       = 11.291 + 0.0157 S
net loss L        = min(S + I, E × area / 1000)
available A       = max(0, S + I − L − 830)
release R         = min(A, 1000, max(0, requested release))
spill Q           = max(0, S + I − L − R − 3340)
next storage      = S + I − L − R − Q
```

The area relation comes from the original Python code. A negative E adds water. The release repair protects the operating minimum whenever possible. If losses alone reduce storage below the minimum, release stops, the physical balance is preserved and the score increases by 100 times the cumulative shortfall below 830 divided by 830. Check `below_min_mcm` before using a solution. No terminal storage target is imposed. Report final storage because a finite-horizon solution may draw down reserves.

Open-loop decisions are fractions of the 1,000 MCM outlet limit, one per month. Optimization sees the full record. Feedback rules use the monthly index and available water, assuming the current month's net inflow is known at decision time. They never inspect later observations during simulation.

## Elevation and generation

The cubic elevation function in metres is H(S) = a + bS + cS² + dS³. The coefficients differ substantially across sources.

| CLI curve | a | b | c | d | Source |
| --- | ---: | ---: | ---: | ---: | --- |
| `weed` (default) | 249.833 | 0.05872 | −1.73e−5 | 1.526e−9 | [Weed optimization study, p. 7](https://watermanagement.ucdavis.edu/download_file/view_inline/390#page=7), [DOI](https://doi.org/10.1007/s11269-016-1407-6) |
| `pdf` | 249.83364 | 0.58720 | −1.37e−5 | 1.526e−9 | [Bundled article, p. 10](hydrology-06-00005.pdf#page=10) |
| `legacy` | 249.83364 | 0.58720 | −1.37e−5 | 1.562e−9 | [Original Python model](https://github.com/thieu1995/reservoir-operation-optimization/blob/2563373/src/models/problem.py) |

At initial storage the printed PDF curve gives an elevation above 1,000 m, so modest releases can reach the plant cap. The default uses the alternative published curve as a sensitivity assumption. Verify a site-specific curve before interpreting energy estimates. The legacy switch changes coefficients only. The new simulation repairs releases, accounts explicitly for spill and uses an exact 30-day flow conversion. The archived [60-month DE runs](../src/data/results/hrop_60m/all-models-metrics.csv) both recorded zero power loss, while table 6 in the article reports a best CSS value of 7.353. Different algorithms, budgets and model implementations preclude direct ranking.

```text
effective head h (m) = (H(S) + H(next storage)) / 2 − 172
flow r (m³/s)        = R × 1,000,000 / (30 × 86,400)
power P (MW)         = clip(9.81 × 0.9 × r × h / (1000 × 0.417), 0, 650)
energy (GWh)         = sum(P) × 0.417 × 720 / 1000
```

Only controlled releases contribute to generation. Energy assumes the specified plant factor applies over each 30-day month.

## Objectives and policy choices

Supply loss **U** is the sum of squared deviations ((D − Y) / 831.1)², where D is demand and Y is release or the explicit delivery when modeled. It penalizes overdelivery as well as underdelivery. Hydropower loss **Hₚ** is the sum of (1 − P / 650) for one plant. For the two-objective weighted cases below the score before storage penalties is wU + (1 − w)V. The scales of the two objectives can differ, so a weight of 0.5 need not imply equal influence.

The following variants adapt ideas from the linked research. Their numerical stress factors, weights and simplified routing are experimental choices for this repository.

### Supply and power trade-off

Use V = Hₚ. Repeat the scalar problem over a grid of w and retain feasible points with no other sampled point at least as good in both objectives and strictly better in one. This produces an empirical frontier. A weighted sum can miss nonconvex regions. See the [review of optimal reservoir control and direct policy search](https://doi.org/10.1029/2021WR029927).

### Drought hedging

Following the idea of [hedging against future shortages](https://doi.org/10.1029/2006WR005481), optimize U through a repeating rule. The first 12 variables scale thresholds T between 0 and 2,510 MCM. The last variable f lies in [0, 1]. Request full demand if A ≥ T, otherwise request D × (f + (1 − f) A / T). A zero threshold recovers standard operation. The release cap still applies.

The [validation script](../examples/hedging.py) fits on months 1–240, then resets storage to 1,430 for every frozen policy on months 241–480. It compares all policies with standard operation under 100%, 80% and 60% of the second half's inflows. Do not select or tune policies using these validation scores if you intend to report them as independent tests.

### Robust hedging

Use the same 13 variables for three runs, each starting from the same storage. Keep the nominal record, multiply inflows by 0.75 throughout, or halve inflows in months 13–36 only. Minimize half the mean plus half the maximum penalized supply score. These scenarios express stress assumptions without fitted probabilities. Generic metrics refer to nominal conditions. The other traces have `dry_` and `pulse_` prefixes. See [robust reservoir operation under inflow uncertainty](https://repository.tudelft.nl/record/uuid%3Abf13cd9e-a443-4c22-9551-5dc0caf4ab45).

### Environmental flow

Following work on [environmental flows downstream of dams](https://doi.org/10.1002/rra.1477), set an illustrative minimum F = 0.3I, including any inflow scaling. First credit spill toward F. Reserve as much controlled flow as needed and available, then divert up to demand from the remaining release. Supply Y is the diversion. River flow is R + Q − Y. Use V = sum((max(0, F − river flow) / 831.1)²). This priority rule can still miss the target. An inflow-scaled target also shrinks under drought, which matters when comparing scenarios.

### Seasonal high-flow mitigation

Optimize 12 target storage levels, each from 830 to 3,340 MCM. Request the nonnegative volume above the current month's target after surface loss and inflow. Let V = sum((max(0, R + Q − 900) / 900)²). The 900 MCM threshold is illustrative. The monthly model cannot represent flood peaks, subdaily routing or dam safety limits. See [research on flood storage and hydropower coordination](https://www.sciencedirect.com/science/article/pii/S0022169425012648).

### Synthetic cascade

Use two identical reservoirs with independent local elevation references. The first N decisions control the upstream reservoir and the last N control the downstream reservoir. Allocate 70% of catchment inflow upstream and 30% directly downstream. Route all upstream release and spill into the lower reservoir in the same month. Each reservoir has its own surface losses. Only the lower outlet supplies demand. Use V equal to the average of both power losses. Total energy adds generation from both plants. Unprefixed storage and spill describe the lower plant. See the [single- and multi-reservoir hydropower study](https://doi.org/10.1007/s11269-016-1407-6).

## Diagnostics

- Monthly deficit is max(0, D − Y). Time reliability is the share of months with deficit ≤ 10⁻⁸ MCM. Volume reliability is one minus total deficit divided by total demand.
- `monthly.csv` uses zero-based indices. `requested` is the proposed volume and `release` the executed volume. `start` and `end` record consecutive storage states.
- `decision.csv` stores the normalized optimizer vector. To replay a run, construct the same Study with the saved model, input settings, curve and weight, then call `study.evaluate(x)`.
- Treat optimizer seeds as replications of the search on fixed inputs. They do not measure climatic uncertainty. Reserve independent periods or sites for that purpose.
