"""Synthetic multi-reservoir experiments driven by a single catchment record."""
from dataclasses import replace

import numpy as np

from .water import CAPACITY_MW, metrics, simulate


def combined(data, stations, delivery):
    """Report totals and retain each station's water balance for independent audits."""
    trace = {key: sum(tr[key] for tr in stations.values())
             for key in ("start", "end", "release", "requested", "loss", "spill")}
    trace.update(inflow=data.inflow, demand=data.demand, delivery=delivery,
                 power_mw=sum(tr["power_mw"] for tr in stations.values()))
    shortfall = 0.
    for name, tr in stations.items():
        shortfall += np.maximum(data.minimum - tr["end"], 0.).sum()
        trace.update({name + "_" + k: v for k, v in tr.items() if k != "demand"})
    stats = metrics(data, trace)
    # Normalize power by installed system capacity. Check the reserve at each
    # plant separately so surplus storage elsewhere cannot hide violations.
    stats.update(hydro_loss=np.sum(1 - trace["power_mw"] / (CAPACITY_MW * len(stations))),
                 below_min_mcm=shortfall)
    return stats, trace


def parallel(data, x, curve):
    """Two independent outlets serve one demand, with seasonal sharing rules."""
    # The first twelve decisions hedge total demand. The other twelve allocate
    # the request before local storage constraints are applied at either plant.
    fractions, shares = np.split(x, 2)
    total = data.demand * np.resize(fractions, len(data.inflow))
    left = total * np.resize(shares, len(total))
    a = simulate(replace(data, inflow=.65 * data.inflow), left, curve)
    b = simulate(replace(data, inflow=.35 * data.inflow), total - left, curve)
    stats, trace = combined(data, {"a": a, "b": b}, a["release"] + b["release"])
    # Both plants have the same active capacity. Compare end-of-month fill ratios.
    gap = (a["end"] - b["end"]) / (data.maximum - data.minimum)
    trace["fill_gap"] = gap
    stats["balance_loss"] = np.sum(gap**2)
    return stats, trace


def transfer(data, x, curve):
    """Two separate demand centres connected by a one-way pumped canal."""
    donor_need = .4 * data.demand
    buyer_need = data.demand - donor_need
    # Donor serves its own demand first. Only the remaining controlled
    # release can enter the canal, after passing through the first turbine.
    target = np.resize(x, len(data.inflow)) * 200.
    donor = simulate(replace(data, inflow=.7 * data.inflow), donor_need + target, curve)
    local = np.minimum(donor["release"], donor_need)
    exported = donor["release"] - local
    canal_loss = .1 * exported
    inflow = .3 * data.inflow + exported - canal_loss
    buyer = simulate(replace(data, inflow=inflow), buyer_need, curve)
    stats, trace = combined(data, {"donor": donor, "buyer": buyer}, local + buyer["release"])
    # Pumping energy in GWh for a 40 m lift, 80% efficiency and MCM volumes.
    pumping = 9.81 * 40 * exported / (.8 * 3600)
    trace.update(exported=exported, canal_loss=canal_loss, pumping_gwh=pumping,
                 donor_delivery=local, buyer_delivery=buyer["release"])
    stats.update(pumping_gwh=pumping.sum(), net_gwh=stats["energy_gwh"] - pumping.sum(),
                 transfer_mcm=exported.sum(), pump_loss=np.sum(exported / 200.))
    return stats, trace


def confluence(data, x, curve):
    """Two tributary headwater reservoirs discharge into a common lower reservoir."""
    stations = {}
    routed = .2 * data.inflow
    # Seasonal target storage uses 12 parameters per reservoir. Draw down
    # whenever the available active water exceeds the current month's target.
    for name, share, rule in zip(("a", "b", "c"), (.45, .35, .2), np.split(x, 3)):
        inflow = routed if name == "c" else share * data.inflow
        targets = rule * (data.maximum - data.minimum)

        def request(t, active):
            return max(0., active - targets[t % 12])

        tr = simulate(replace(data, inflow=inflow), request, curve)
        stations[name] = tr
        if name != "c":
            routed = routed + tr["release"] + tr["spill"]

    lower = stations["c"]
    stats, trace = combined(data, stations, lower["release"])
    outflow = lower["release"] + lower["spill"]
    excess = np.maximum(0., outflow - 900.)
    trace.update(outflow=outflow, excess=excess)
    stats.update(high_flow_mcm=excess.sum(), flood_loss=np.sum((excess / 900.) ** 2))
    return stats, trace


def delayed_network(data, x, curve):
    """Four stations A → C → D and B → D, with one monthly step per link."""
    stations = {}
    arrivals = {name: share * data.inflow for name, share in
                zip("abcd", (.4, .3, .2, .1))}
    # Empty channels initially. The last month's discharges remain in transit
    # beyond the horizon instead of wrapping around to the first month.
    transit = np.zeros_like(data.inflow, dtype=float)
    for name, destination, schedule in zip("abcd", ("c", "d", "d", None), np.split(x, 4)):
        tr = simulate(replace(data, inflow=arrivals[name]), schedule * data.outlet, curve)
        stations[name] = tr
        if destination:
            flow = tr["release"] + tr["spill"]
            arrivals[destination][1:] += flow[:-1]
            transit += flow

    # The town diverts controlled water at D. The remaining water plus spill
    # supports the downstream river. Environmental releases compete with supply.
    outlet = stations["d"]
    delivery = np.minimum(outlet["release"], data.demand)
    river = outlet["release"] + outlet["spill"] - delivery
    target = .2 * data.inflow
    gap = np.maximum(0., target - river)
    stats, trace = combined(data, stations, delivery)
    trace.update(river=river, target=target, transit_end=transit,
                 transit_start=np.r_[0., transit[:-1]])
    stats.update(final_transit_mcm=transit[-1], eco_deficit_mcm=gap.sum(),
                 eco_loss=np.sum((gap / data.demand.max())**2))
    return stats, trace
