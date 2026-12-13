"""Paired candidate and elapsed-time trials for full and screened symmetric 2-opt."""
import argparse
import json
import platform
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from combinatorial_opt import knapsack, tsp
from combinatorial_opt.instances import structured_problem
from combinatorial_opt.problems import demo_problem


def repair_pilot(seed):
    problem = demo_problem("knapsack", 48, seed)
    parent = knapsack.greedy_selection(problem)
    rng = random.Random(3)
    over = same = 0
    for _ in range(1000):
        proposal = parent.copy()
        for i in rng.sample(range(len(parent)), rng.choice([1, 2])):
            proposal[i] ^= 1
        over += sum(w*x for w, x in zip(problem.weights, proposal)) > problem.capacity
        same += knapsack.repair(problem, proposal) == parent
    return dict(instance_seed=seed, proposals=1000, overweight=over, repaired_to_parent=same)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT/"benchmarks/efficiency.json")
    args = parser.parse_args()
    trials = []
    for seed in [101, 203, 307]:
        problem = structured_problem("tsp", 96, seed, "uniform")
        for scoring in ("full", "delta"):
            tsp.two_opt(problem, 100, scoring=scoring)
        for repeat in range(5):
            modes = ("delta", "full") if repeat % 2 else ("full", "delta")
            for comparison, budget, seconds in [("equal_candidates", 6000, None), ("wall_clock", 1000000, 0.012)]:
                pair = {}
                for scoring in modes:
                    result = tsp.two_opt(problem, budget, scoring=scoring, time_limit_seconds=seconds)
                    pair[scoring] = result
                    trials.append(dict(comparison=comparison, instance_seed=seed, repeat=repeat, scoring=scoring,
                                       cap=budget, time_limit_seconds=seconds, elapsed_seconds=result.elapsed_seconds,
                                       objective=result.objective, evaluations=result.evaluations,
                                       full_evaluations=result.full_evaluations, delta_checks=result.delta_checks,
                                       stop_reason=result.stop_reason))
                if comparison == "equal_candidates":
                    assert pair["full"].solution == pair["delta"].solution
                    assert pair["full"].history == pair["delta"].history
    ratios = [a["elapsed_seconds"]/b["elapsed_seconds"] for a in trials for b in trials
              if a["comparison"] == b["comparison"] == "equal_candidates" and a["scoring"] == "full"
              and b["scoring"] == "delta" and (a["repeat"], a["instance_seed"]) == (b["repeat"], b["instance_seed"])]
    record = dict(python=sys.version.split()[0], platform=platform.platform(), cities=96, trials=trials,
                  median_paired_speedup=statistics.median(ratios), pilot=[repair_pilot(s) for s in [31, 37]])
    args.out.write_text(json.dumps(record, indent=2)+"\n")
    print(f"{len(trials)} trials, median equal-candidate speed ratio {statistics.median(ratios):.2f}")


if __name__ == "__main__":
    main()
