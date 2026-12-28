"""Small real-coded NSGA-II baseline for direct vector optimization."""
import numpy as np


def rank_and_crowding(losses, violation):
    """Minimize all columns. A smaller constraint violation always wins."""
    left, right = losses[:, None, :], losses[None, :, :]
    better = np.all(left <= right, axis=2) & np.any(left < right, axis=2)
    smaller = violation[:, None] < violation[None, :]
    dominates = smaller | ((violation[:, None] == violation[None, :]) & better)
    count = dominates.sum(axis=0)
    rank = np.empty(len(losses), dtype=int)
    crowding = np.zeros(len(losses))
    level = 0
    while np.any(count == 0):
        ids = np.flatnonzero(count == 0)
        rank[ids] = level
        # Normalize within each front so units do not set the diversity scale.
        for column in losses.T:
            order = ids[np.argsort(column[ids], kind="stable")]
            values = column[order]
            span = values[-1] - values[0]
            if span > 0:
                crowding[order[[0, -1]]] = np.inf
                crowding[order[1:-1]] += (values[2:] - values[:-2]) / span
        count[ids] = -1
        count -= dominates[ids].sum(axis=0)
        level += 1
    return rank, crowding


def optimize(evaluate, dimensions, seed, generations, population):
    """Return final decisions, losses, violations and feasible-front sizes."""
    rng = np.random.default_rng(seed)
    x = rng.random((population, dimensions))

    def score(batch):
        values, gaps = zip(*(evaluate(row) for row in batch))
        if not np.isfinite(values).all() or not np.isfinite(gaps).all():
            raise ValueError("Nonfinite objective or constraint violation")
        return np.asarray(values), np.asarray(gaps)

    losses, violation = score(x)
    history = []
    for generation in range(generations + 1):
        rank, crowding = rank_and_crowding(losses, violation)
        history.append(np.count_nonzero((rank == 0) & (violation == 0)))
        if generation == generations:
            break

        # Binary tournaments followed by uniform crossover and Gaussian mutation.
        a, b = rng.integers(population, size=(2, 2, population))
        pick_a = (rank[a] < rank[b]) | ((rank[a] == rank[b]) & (crowding[a] > crowding[b]))
        first, second = x[np.where(pick_a, a, b)]
        child = np.where(rng.random(x.shape) < .5, first, second)
        mutate = rng.random(x.shape) < 1 / dimensions
        child = np.clip(child + mutate * rng.normal(0., .1, x.shape), 0., 1.)
        costs, gaps = score(child)

        # Environmental selection from the union of parents and offspring.
        losses = np.vstack([losses, costs])
        violation = np.concatenate([violation, gaps])
        rank, crowding = rank_and_crowding(losses, violation)
        keep = np.lexsort((rng.random(len(rank)), -crowding, rank))[:population]
        x = np.vstack([x, child])[keep]
        losses, violation = losses[keep], violation[keep]
    return x, losses, violation, history
