"""Experiment definitions and objective functions."""
from dataclasses import dataclass, replace

import numpy as np

from .water import (CAPACITY_MW, CURVES, DATA, HORIZONS, PLANT_FACTOR, Series,
                    load_dez, metrics, simulate)
from .networks import confluence, delayed_network, parallel, transfer


def hedging_rule(data, x):
    """Twelve seasonal thresholds plus one shared minimum delivery fraction."""
    thresholds = x[:12] * (data.maximum - data.minimum)
    floor = x[12]

    def request(t, active):
        threshold = thresholds[t % 12]
        # Ration progressively when available water falls below the threshold.
        fraction = 1. if active >= threshold else floor + (1 - floor) * active / threshold
        return fraction * data.demand[t]

    return request


# All vector objectives are minimized. Keep unrelated formulations separate.
OBJECTIVES = {
    "tradeoff": ("supply_loss", "hydro_loss"),
    "environment": ("supply_loss", "eco_loss"),
    "flood": ("supply_loss", "flood_loss"),
    "cascade": ("supply_loss", "hydro_loss"),
    "epsilon": ("deficit_mcm", "hydro_loss"),
    "parallel": ("supply_loss", "balance_loss"),
    "transfer": ("supply_loss", "pump_loss"),
    "confluence": ("supply_loss", "hydro_loss", "flood_loss"),
    "network": ("supply_loss", "hydro_loss", "eco_loss"),
}
MODELS = ("supply", "hydro", "hedging", "robust", *OBJECTIVES)
WEIGHTED = tuple(m for m in OBJECTIVES if m != "epsilon" and len(OBJECTIVES[m]) == 2)
THREE_OBJECTIVES = tuple(m for m in OBJECTIVES if len(OBJECTIVES[m]) == 3)


@dataclass(frozen=True)
class Study:
    model: str
    data: Series
    curve: str = "weed"
    weight: float = 0.5
    min_reliability: float = 0.75
    preferences: tuple = (1/3, 1/3, 1/3)

    @property
    def dimensions(self):
        if self.model == "network":
            return 4 * len(self.data.inflow)
        if self.model == "confluence":
            return 36
        if self.model == "parallel":
            return 24
        if self.model == "cascade":
            return 2 * len(self.data.inflow)
        if self.model in ("flood", "transfer"):
            return 12
        if self.model in ("hedging", "robust"):
            return 13
        return len(self.data.inflow)

    def evaluate(self, x):
        """Decode unit-interval decisions and return scalar loss, diagnostics and trace."""
        if self.model == "robust":
            return self.robust_score(x)
        if self.model == "cascade":
            return self.cascade_score(x)
        if self.model in THREE_OBJECTIVES:
            simulator = confluence if self.model == "confluence" else delayed_network
            stats, trace = simulator(self.data, x, self.curve)
            loss = sum(w * stats[k] for w, k in zip(self.preferences, OBJECTIVES[self.model]))
            return loss + 100 * stats["below_min_mcm"] / self.data.minimum, stats, trace
        if self.model in ("parallel", "transfer"):
            simulate_network = parallel if self.model == "parallel" else transfer
            stats, trace = simulate_network(self.data, x, self.curve)
            first, second = OBJECTIVES[self.model]
            loss = self.weight * stats[first] + (1 - self.weight) * stats[second]
            return loss + 100 * stats["below_min_mcm"] / self.data.minimum, stats, trace
        if self.model == "hedging":
            request = hedging_rule(self.data, x)
        elif self.model == "flood":
            # Draw down toward a seasonal target, subject to outlet capacity.
            targets = x * (self.data.maximum - self.data.minimum)

            def request(t, active):
                return max(0., active - targets[t % 12])
        else:
            request = x * self.data.outlet
        trace = simulate(self.data, request, self.curve)
        if self.model == "environment":
            # Illustrative pass-through target below the diversion. Spill stays in
            # the river, so only the remaining requirement uses turbine outflow.
            target = 0.3 * self.data.inflow
            reserved = np.maximum(0., target - trace["spill"])
            delivery = np.minimum(self.data.demand, np.maximum(0., trace["release"] - reserved))
            river = trace["release"] + trace["spill"] - delivery
            trace.update(target=target, delivery=delivery, river=river)
        stats = metrics(self.data, trace)
        if self.model == "epsilon":
            # Maximize energy subject to a minimum fraction of demand delivered.
            # Feasible scores are in [0, 1]. Infeasible ones prioritize the gap.
            gap = max(0., self.min_reliability - stats["volume_reliability"])
            stats.update(reliability_gap=gap, min_reliability=self.min_reliability)
            loss = 2 + gap if gap > 1e-10 else stats["hydro_loss"] / len(self.data.inflow)
        elif self.model == "tradeoff":
            # Both losses are dimensionless sums over the same months.
            loss = self.weight * stats["supply_loss"] + (1 - self.weight) * stats["hydro_loss"]
        elif self.model == "hedging":
            loss = stats["supply_loss"]
        elif self.model == "flood":
            # A monthly high-flow proxy only. Actual flood routing needs finer time steps.
            outflow = trace["release"] + trace["spill"]
            excess = np.maximum(0., outflow - 900.)
            trace.update(outflow=outflow, excess=excess,
                         target_storage=np.resize(targets, len(outflow)) + self.data.minimum)
            stats.update(high_flow_mcm=excess.sum(), high_flow_months=np.count_nonzero(excess),
                         flood_loss=np.sum((excess / 900.) ** 2))
            loss = self.weight * stats["supply_loss"] + (1 - self.weight) * stats["flood_loss"]
        elif self.model == "environment":
            gap = np.maximum(0., target - river)
            stats.update(eco_deficit_mcm=gap.sum(), eco_reliability=np.mean(gap <= 1e-8),
                         eco_loss=np.sum((gap / self.data.demand.max()) ** 2))
            loss = self.weight * stats["supply_loss"] + (1 - self.weight) * stats["eco_loss"]
        else:
            loss = stats[self.model + "_loss"]
        return loss + 100 * stats["below_min_mcm"] / self.data.minimum, stats, trace

    def cascade_score(self, x):
        """Two identical synthetic plants in series, with zero monthly routing lag."""
        upstream, downstream = np.split(x * self.data.outlet, 2)
        upper = replace(self.data, inflow=.7 * self.data.inflow)
        first = simulate(upper, upstream, self.curve)
        # Route both spill and controlled releases. Split the original catchment
        # inflow so the local tributary does not duplicate upstream runoff.
        local = .3 * self.data.inflow
        lower = replace(self.data, inflow=local + first["release"] + first["spill"])
        trace = simulate(lower, downstream, self.curve)
        stats = metrics(lower, trace)
        stats.update(upper_final_mcm=first["end"][-1], upper_spill_mcm=first["spill"].sum())
        stats["below_min_mcm"] += np.maximum(upper.minimum - first["end"], 0.).sum()
        stats["energy_gwh"] += first["power_mw"].sum() * PLANT_FACTOR * 30 * 24 / 1000
        stats["hydro_loss"] = .5 * (stats["hydro_loss"] + np.sum(1 - first["power_mw"] / CAPACITY_MW))
        trace.update(local_inflow=local)
        trace.update({"upper_" + k: v for k, v in first.items() if k != "demand"})
        loss = self.weight * stats["supply_loss"] + (1 - self.weight) * stats["hydro_loss"]
        return loss + 100 * stats["below_min_mcm"] / self.data.minimum, stats, trace

    def robust_score(self, x):
        """One shared policy across three scenarios, with equal mean and worst-case weights."""
        baseline = replace(self, model="hedging")
        nominal, stats, trace = baseline.evaluate(x)
        scores = [nominal]
        # Two hypothetical stresses. Reuse the same decision without looking ahead.
        pulse = self.data.inflow.copy()
        pulse[12:36] *= .5
        for label, inflow in [("dry", .75 * self.data.inflow), ("pulse", pulse)]:
            scenario = replace(self.data, inflow=inflow)
            score, _, stressed = replace(baseline, data=scenario).evaluate(x)
            scores.append(score)
            stats[label + "_score"] = score
            trace.update({label + "_" + k: v for k, v in stressed.items()})
        stats.update(nominal_score=nominal, mean_score=np.mean(scores), worst_score=max(scores))
        return .5 * (stats["mean_score"] + stats["worst_score"]), stats, trace
