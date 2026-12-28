"""Monthly Dez experiments. All volumes in million cubic metres (MCM)."""
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from scipy.io import loadmat

DATA = Path(__file__).resolve().parents[1] / "data" / "Dez_data.mat"
HORIZONS = (60, 240, 480)
# Coefficients in ascending powers of storage. See README before comparing scores.
CURVES = {
    "weed": (249.833, 0.05872, -1.73e-5, 1.526e-9),
    "pdf": (249.83364, 0.58720, -1.37e-5, 1.526e-9),
    "legacy": (249.83364, 0.58720, -1.37e-5, 1.562e-9),
}
CAPACITY_MW = 650.0
PLANT_FACTOR = 0.417


@dataclass(frozen=True)
class Series:
    inflow: np.ndarray
    demand: np.ndarray
    loss_mm: np.ndarray
    initial: float = 1430.
    minimum: float = 830.
    maximum: float = 3340.
    outlet: float = 1000.


def load_dez(months, evaporation=True, inflow_factor=1.0):
    if months not in HORIZONS or not np.isfinite(inflow_factor) or inflow_factor < 0:
        raise ValueError("Expected 60, 240 or 480 months and a finite nonnegative inflow factor")
    data = loadmat(DATA)
    inflow, demand, loss = (data[key + str(months)].ravel().astype(float)
                            for key in ("Inflow", "Demand", "Loss"))
    return Series(inflow * inflow_factor, demand, loss if evaporation else np.zeros(months))


def simulate(data, request, curve="weed"):
    """Request can be a schedule or a rule of (month index, available active water)."""
    n = len(data.inflow)
    storage = np.empty(n + 1)
    storage[0] = data.initial
    requested, release, loss, spill = np.empty((4, n))
    feedback = callable(request)
    for t, inflow in enumerate(data.inflow):
        # Negative net evaporation represents a gain. Limit losses to water present.
        area = 11.291 + 0.0157 * storage[t]
        loss[t] = min(data.loss_mm[t] * area / 1000, storage[t] + inflow)
        water = storage[t] + inflow - loss[t]
        active = max(0., water - data.minimum)
        requested[t] = request(t, active) if feedback else request[t]
        # Repair infeasible releases before scoring. Never manufacture water in drought.
        release[t] = min(max(0., requested[t]), data.outlet, active)
        spill[t] = max(0., water - release[t] - data.maximum)
        storage[t+1] = water - release[t] - spill[t]

    level = np.polynomial.polynomial.polyval(storage, CURVES[curve])
    head = (level[:-1] + level[1:]) / 2 - 172.
    # Convert MCM per 30-day month to m³/s. Spill bypasses the turbine.
    flow = release * 1e6 / (30 * 86400)
    power = np.clip(9.81 * 0.9 * flow * head / (1000 * PLANT_FACTOR), 0, CAPACITY_MW)
    return dict(inflow=data.inflow, demand=data.demand, start=storage[:-1], loss=loss,
                requested=requested, release=release, spill=spill, end=storage[1:],
                head_m=head, power_mw=power)


def metrics(data, trace):
    error = data.demand - trace.get("delivery", trace["release"])
    deficit = np.maximum(error, 0.)
    power = trace["power_mw"]
    return dict(
        supply_loss=np.sum((error / data.demand.max()) ** 2),
        hydro_loss=np.sum(1 - power / CAPACITY_MW),
        deficit_mcm=deficit.sum(), worst_deficit_mcm=deficit.max(),
        reliability=np.mean(deficit <= 1e-8),
        volume_reliability=1 - deficit.sum() / data.demand.sum(),
        energy_gwh=power.sum() * PLANT_FACTOR * 30 * 24 / 1000,
        spill_mcm=trace["spill"].sum(), final_mcm=trace["end"][-1],
        below_min_mcm=np.maximum(data.minimum - trace["end"], 0.).sum(),
    )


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
}
MODELS = ("supply", "hydro", "hedging", "robust", *OBJECTIVES)
WEIGHTED = tuple(m for m in OBJECTIVES if m != "epsilon")


@dataclass(frozen=True)
class Study:
    model: str
    data: Series
    curve: str = "weed"
    weight: float = 0.5
    min_reliability: float = 0.75

    @property
    def dimensions(self):
        if self.model == "cascade":
            return 2 * len(self.data.inflow)
        if self.model == "flood":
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
