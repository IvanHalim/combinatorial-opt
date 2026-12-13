"""Reproducible experiments; objective budgets are not equal wall-clock budgets."""
import hashlib
import json
import math
import platform
import statistics
import sys
import time
from . import __version__, tsp, knapsack, scheduling
from .problems import integer, validate_schedule
from .cp_reference import solve_cp_sat, cp_reference

REGISTRY = dict(tsp=tsp.ALGORITHMS, knapsack=knapsack.ALGORITHMS, jobshop=scheduling.ALGORITHMS)
DETERMINISTIC = {"nearest_neighbor", "two_opt", "greedy", "job_order", "shortest_processing_time"}


def reference_for(problem, cp_sat_seconds=None):
    if cp_sat_seconds is not None:
        return cp_reference(problem, solve_cp_sat(problem, cp_sat_seconds))
    if problem.kind == "tsp":
        if len(problem.points) <= 16:
            result = tsp.held_karp(problem)
            return dict(kind="optimum", label="Held–Karp optimum", value=result.objective, result=result.to_dict())
        # Every Hamiltonian cycle contains a spanning tree after deleting an edge.
        visited, total = {0}, 0.0
        distances = [problem.distances[0][j] for j in range(len(problem.points))]
        while len(visited) < len(distances):
            j = min((j for j in range(len(distances)) if j not in visited), key=lambda j: distances[j])
            total += distances[j]
            visited.add(j)
            for k in range(len(distances)):
                if k not in visited:
                    distances[k] = min(distances[k], problem.distances[j][k])
        return dict(kind="lower_bound", label="MST lower bound (not a known optimum)", value=total)
    if problem.kind == "knapsack":
        cells = len(problem.weights)*(min(problem.capacity, sum(problem.weights))+1)
        if cells <= 2_000_000:
            result = knapsack.dynamic_programming(problem)
            return dict(kind="optimum", label="Dynamic-programming optimum", value=result.objective, result=result.to_dict())
        remaining, value = problem.capacity, 0.0
        for i in sorted(range(len(problem.weights)), key=lambda i: -problem.values[i]/problem.weights[i]):
            amount = min(remaining, problem.weights[i])
            value += problem.values[i]*amount/problem.weights[i]
            remaining -= amount
        return dict(kind="upper_bound", label="Fractional-knapsack upper bound", value=value)
    return dict(kind="lower_bound", label="Job / machine-load lower bound (not a known optimum)", value=problem.lower_bound())


def gap_percent(value, reference, sense):
    bound = reference["value"]
    if bound == 0:
        return 0.0 if value == 0 else None
    delta = value-bound if sense == "min" else bound-value
    if reference.get("kind") == "best_known_feasible":
        return 100*delta/abs(bound)
    if delta < 0 and not math.isclose(value, bound, rel_tol=1e-12, abs_tol=1e-12):
        raise ValueError("feasible objective contradicts the reference certificate")
    return 100*max(0.0, delta)/abs(bound)


def target_hit(value, target, sense):
    return (value <= target if sense == "min" else value >= target) or math.isclose(value, target, rel_tol=1e-12, abs_tol=1e-12)


def instance_hash(problem):
    encoded = json.dumps(problem.to_dict(), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def run_experiment(problem, budget=2000, seeds=(0, 1, 2), algorithms=None, parameters=None,
                   *, variants=None, target=None, reference=None, cp_sat_seconds=None):
    integer(budget, "budget", 1, 1_000_000)
    if not seeds or len(seeds) > 100 or len(set(seeds)) != len(seeds):
        raise ValueError("provide 1–100 distinct solver seeds")
    for seed in seeds:
        integer(seed, "solver seed", 0, 2**32-1)
    algorithms = list(REGISTRY[problem.kind]) if algorithms is None else list(algorithms)
    if not algorithms or len(set(algorithms)) != len(algorithms) or any(a not in REGISTRY[problem.kind] for a in algorithms):
        raise ValueError(f"algorithms must be distinct names from {list(REGISTRY[problem.kind])}")
    parameters = {} if parameters is None else parameters
    if not isinstance(parameters, dict) or not all(isinstance(settings, dict) for settings in parameters.values()):
        raise ValueError("parameters must be a mapping of algorithm names to parameter mappings")
    if any(key not in algorithms for key in parameters):
        raise ValueError("parameter keys must match selected algorithms")
    if variants is None:
        variants = {a: (a, parameters.get(a, {})) for a in algorithms}
    elif (not isinstance(variants, dict) or not variants or parameters or
          any(not isinstance(label, str) or not label or not isinstance(spec, (list, tuple)) or len(spec) != 2
              or spec[0] not in algorithms or not isinstance(spec[1], dict) for label, spec in variants.items())):
        raise ValueError("variants must map labels to (selected method, parameters)")
    if reference is not None and cp_sat_seconds is not None:
        raise ValueError("choose one reference source")
    if reference is None:
        started = time.perf_counter()
        reference = reference_for(problem, cp_sat_seconds)
        reference["elapsed_seconds"] = time.perf_counter()-started
    if target is None:
        target = reference["value"]
    if type(target) not in (float, int) or not math.isfinite(target):
        raise ValueError("target must be a finite objective value")
    runs = []
    for label, (algorithm, settings) in variants.items():
        for seed in seeds[:1] if algorithm in DETERMINISTIC else seeds:
            try:
                result = REGISTRY[problem.kind][algorithm](problem, budget=budget, seed=seed, **settings)
            except TypeError as exc:
                raise ValueError(f"invalid parameters for {algorithm}: {exc}") from exc
            row = result.to_dict()
            row.update(algorithm=label, method=algorithm, seed=seed, status="feasible")
            row["reference_gap_percent"] = gap_percent(result.objective, reference, problem.sense)
            first = next((i for i, h in enumerate(result.history) if target_hit(h["best"], target, problem.sense)), None)
            row.update(target_hit=first is not None,
                       target_evaluation=None if first is None else result.history[first]["evaluations"],
                       target_seconds=None if first is None else result.history_seconds[first])
            if problem.kind == "jobshop":
                row["schedule"] = problem.decode(result.solution, result.parameters.get("decoder", "append"))
                if validate_schedule(problem, row["schedule"]) != result.objective:
                    raise RuntimeError("schedule disagrees with the scored makespan")
            runs.append(row)
    summary = []
    for algorithm in variants:
        rows = [r for r in runs if r["algorithm"] == algorithm]
        values = [r["objective"] for r in rows]
        best = min(values) if problem.sense == "min" else max(values)
        gaps = [r["reference_gap_percent"] for r in rows if r["reference_gap_percent"] is not None]
        hits = [r for r in rows if r["target_hit"]]
        summary.append(dict(algorithm=algorithm, runs=len(rows), best=best, target_hits=len(hits),
                            success_rate=len(hits)/len(rows),
                            median_hit_seconds=statistics.median(r["target_seconds"] for r in hits) if hits else None,
                            mean=statistics.mean(values), median=statistics.median(values),
                            stdev=statistics.stdev(values) if len(values)>1 else 0.0,
                            mean_gap_percent=statistics.mean(gaps) if gaps else None,
                            median_seconds=statistics.median(r["elapsed_seconds"] for r in rows),
                            median_evaluations=statistics.median(r["evaluations"] for r in rows)))
    data = problem.to_dict()
    return dict(schema_version=2, instance=data, instance_sha256=instance_hash(problem), target=target,
                sense=problem.sense, budget=budget, seeds=list(seeds), reference=reference,
                runs=runs, summary=summary,
                metadata=dict(package_version=__version__, python=sys.version.split()[0], platform=platform.platform(),
                              budget_unit="candidate scores including initialization",
                              note="Full objective calls and edge-delta checks are separate counters. Solver setup is timed. References and export validation run outside search budgets."))
