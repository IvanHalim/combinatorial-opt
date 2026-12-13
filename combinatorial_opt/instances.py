"""Structured generators. Instance randomness never consumes the solver RNG."""
import math
import random
from .problems import TSP, Knapsack, JobShop, integer


def structured_problem(kind, size, seed, structure, *, capacity_fraction=None, machines=None):
    integer(seed, "instance seed", 0, 2**32-1)
    rng = random.Random(seed)
    label = f"{structure} · n={size} · instance {seed}"
    if kind != "knapsack" and capacity_fraction is not None:
        raise ValueError("capacity_fraction applies to knapsack")
    if kind != "jobshop" and machines is not None:
        raise ValueError("machines applies to jobshop")
    if kind == "tsp":
        integer(size, "city count", 2, 200)
        if structure == "uniform":
            points = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(size)]
        elif structure == "clustered":
            points = []
            for _ in range(size):
                x, y = rng.choice(((15, 15), (85, 25), (50, 85)))
                points.append((rng.gauss(x, 6), rng.gauss(y, 6)))
        else:
            raise ValueError("TSP structure must be uniform or clustered")
        return TSP(tuple((round(x, 3), round(y, 3)) for x, y in points), label)
    if kind == "knapsack":
        integer(size, "item count", 1, 500)
        fraction = 0.35 if capacity_fraction is None else capacity_fraction
        if not math.isfinite(fraction) or not 0 <= fraction <= 1:
            raise ValueError("capacity_fraction must be in [0, 1]")
        weights = tuple(rng.randint(5, 100) for _ in range(size))
        if structure == "uncorrelated":
            values = tuple(rng.randint(1, 120) for _ in weights)
        elif structure == "correlated":
            values = tuple(w + 12 + rng.randint(-3, 3) for w in weights)
        else:
            raise ValueError("knapsack structure must be correlated or uncorrelated")
        return Knapsack(weights, values, int(fraction*sum(weights)), f"{label} · capacity {fraction:g}")
    if kind == "jobshop":
        integer(size, "job count", 1, 50)
        machines = 4 if machines is None else integer(machines, "machine count", 1, 20)
        if structure not in ("balanced", "bottleneck"):
            raise ValueError("jobshop structure must be balanced or bottleneck")
        jobs = []
        for _ in range(size):
            route = rng.sample(range(machines), machines)
            jobs.append(tuple((m, rng.randint(1, 15) * (4 if structure == "bottleneck" and m == 0 else 1)) for m in route))
        return JobShop(tuple(jobs), f"{label} · {machines} machines")
    raise ValueError("unknown problem kind")
