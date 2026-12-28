# Multi-objective and multi-reservoir experiments

[Examples](../examples) · [Network simulator](../src/models/networks.py) · [Monthly balance](models.md) · [Decision variables](../src/models/problem.py)

The new networks are synthetic. Each station uses the same storage limits, initial storage, area curve, surface loss depths and local power model as the single Dez case. Catchment fractions sum to one. The additional reservoirs increase total storage and generating capacity. Cross-network score differences therefore cannot be attributed to routing alone.

For these networks, unprefixed storage, spill, release, loss and power columns sum across stations. That release total includes internal movements. Use `delivery` for water supplied to users. Use station prefixes to reconstruct each local balance. Compute system power loss by dividing total power by the number of plants times 650 MW before subtracting from one and summing over time. Check minimum storage separately at each station.

## Service-constrained hydropower · epsilon

Inspired by the [Karun and Dez multi-purpose study](https://doi.org/10.1371/journal.pone.0156276), constrain volumetric reliability, defined here as one minus total deficit divided by total demand. For threshold r, the violation is max(0, r − reliability). The scalar objective is mean hydropower loss if feasible or 2 plus the violation otherwise, with the original storage penalty added. A reliability gap up to 10⁻¹⁰ is treated as zero.

The frontier compares total deficit and hydropower loss across feasible trials. Every retained solution satisfies its own recorded threshold. To meet a particular commitment, filter by actual `volume_reliability` before selecting a schedule. The direct search uses a single threshold via `--min-reliability`.

## Joint demand · parallel

```text
65% of inflow → A ─┐
                   ├→ shared demand
35% of inflow → B ─┘
```

The first 12 variables request a fraction of each month's demand. The next 12 assign a fraction of that request to A, leaving the rest for B. Each outlet clips its own request to available water. Unmet allocations are not reassigned within the month. Balance loss sums the squared difference between end storages divided by 2,510 MCM before squaring. Supply loss uses combined deliveries. See [parallel reservoir operating rules](https://doi.org/10.1002/2015WR017250) and [multi-objective search for parallel systems](https://www.sciencedirect.com/science/article/abs/pii/S0022169409004703).

## Pumped diversion · transfer

```text
70% of inflow → donor → local users (40% of demand)
                  └→ pump → canal → buyer ← 30% of inflow
                                     └→ users (60% of demand)
```

The donor first requests local demand plus a seasonal transfer target from 0 to 200 MCM. Its controlled release passes through the plant before local supply receives priority. The buyer receives 90% of actual exports in the same month. Both spills leave this system. Check that opening storage plus inflow equals closing storage plus deliveries, spill, surface losses and canal loss.

The second objective sums exported volume divided by 200 MCM. At a constant 40 m lift and 80% efficiency it is proportional to pumping energy. For exported volume V in MCM, pumping requires 9.81 × 40 × V / (0.8 × 3600) GWh. Net generation subtracts this from gross generation. The parameters are illustrative. See [linked inter-basin models](https://doi.org/10.1080/02626667.2014.986484).

## Three-reservoir seasonal rules · confluence

```text
45% → A ─┐
35% → B ─┼→ C → downstream demand and river
20% ─────┘
```

Each station has 12 seasonal target levels in the operating range. Request the nonnegative volume above target after inflow and net losses. All releases and spills from A and B arrive at C in the same month. Only C's controlled release serves demand. The three objectives minimize supply loss, system power loss and squared relative exceedance of 900 MCM per month at C, including its spill. The monthly proxy does not resolve flood peaks.

## Four-reservoir delayed routing · network

```text
40% → A → C ← 20%
          ↓
30% → B → D ← 10%
          ↓
     users and river
```

The decision vector contains four consecutive monthly schedules in station order A, B, C, D. Both controlled release and overflow travel one month per link. Channels start empty. A discharge from A can first contribute to D two months later. The downstream town diverts up to demand from D's release. The river receives D's surplus release and spill. The third loss sums squared positive shortfalls below 20% of contemporaneous catchment inflow, normalized by peak demand before squaring.

Include water still travelling in the final month. For every month verify the following system balance.

```text
start + transit_start + inflow = end + transit_end + loss + delivery + river
```

No endpoint target is imposed. Report final channel and reservoir inventories alongside energy and reliability. This branching example draws on the research direction of [multi-reservoir evolutionary operation](https://www.sciencedirect.com/science/article/pii/S122679882402542X). It does not represent the Han River or a surveyed Dez network.

## Direct Pareto search

The [NSGA-II baseline](../src/models/nsga2.py) follows [Deb et al. (2002)](https://doi.org/10.1109/4235.996017) for nondominated sorting and crowding. It uses binary tournaments, uniform crossover and independent Gaussian mutation with standard deviation 0.1 and probability 1/d per coordinate, where d is the number of decisions. Decisions are clipped to [0, 1]. Each generation selects from parents and children together. Sorting uses quadratic memory in population size.

Smaller total constraint violation takes precedence. Ties use Pareto dominance on the original loss vectors. The final table pools the last population of each seed, filters infeasible rows and drops identical objective vectors. Earlier generations are excluded. The feasible rank-zero count in the history includes duplicate candidates. Direct optimization ignores scalar weights. On three-objective charts, a point dominated in the two displayed axes may still be competitive in the color dimension.

## Matched-budget comparison

Run [the comparison](../examples/pareto_comparison.py) with `python -m examples.pareto_comparison`. The bundled [settings](sample/pareto/settings.json) and [method settings](sample/pareto/comparison_settings.json) use 60 months and 1.2 times observed inflow. Each seed gives NSGA-II 30 candidates for initialization and 15 generations. Each MEALPY method runs three 10-member searches of the same length, assigning 0.8 to one objective and 0.1 to each other objective. For replicate s the three scalar seeds are 100s, 100s+1 and 100s+2. Both approaches use 480 search evaluations. Replaying all 30 final candidates is accounted for separately from optimization.

For each method and seed, the example filters its own final candidates, then measures the union of boxes between feasible nondominated loss vectors and (60, 60, 60), divided by 60³. Higher fractions indicate more dominated volume inside this fixed region. Results depend on objective scaling, reference point and search budget. See the [hypervolume tutorial](https://doi.org/10.1007/s11047-018-9685-y).

| Method | Minimum | Median | Maximum |
| --- | ---: | ---: | ---: |
| DE | 0.3661 | 0.3750 | 0.3833 |
| GWO | 0.3916 | 0.4035 | 0.4326 |
| JADE | 0.3716 | 0.3748 | 0.3980 |
| NSGA-II | 0.3841 | 0.3995 | 0.4068 |
| PSO | 0.3652 | 0.3871 | 0.3961 |

These are [five-seed demonstration results](sample/pareto/comparison.csv). They compare complete search configurations, including the preference choices. Use more replications, test alternative reference points and validate on independent inflows before drawing research conclusions.
