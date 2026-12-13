"""Run the frozen factorial design and aggregate paired, within-instance comparisons."""
import argparse
import csv
import gzip
import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from combinatorial_opt import tsp
from combinatorial_opt.design import comparison_plan
from combinatorial_opt.experiment import instance_hash, reference_for, run_experiment
from combinatorial_opt.instances import structured_problem
from combinatorial_opt.io import export_csv, load_instance
from combinatorial_opt.problems import validate_schedule
from combinatorial_opt.report import save_dashboard


def instances(config):
    for seed in config["instance_seeds"]:
        for size in config["tsp_sizes"]:
            for structure in ("uniform", "clustered"):
                yield structured_problem("tsp", size, seed, structure), dict(size=size, structure=structure, instance_seed=seed)
        for size in config["knapsack_sizes"]:
            for fraction in config["capacity_fractions"]:
                for structure in ("uncorrelated", "correlated"):
                    yield structured_problem("knapsack", size, seed, structure, capacity_fraction=fraction), dict(
                        size=size, structure=structure, capacity_fraction=fraction, instance_seed=seed)
        for size, machines in config["jobshop_sizes"]:
            for structure in ("balanced", "bottleneck"):
                yield structured_problem("jobshop", size, seed, structure, machines=machines), dict(
                    size=size, structure=structure, machines=machines, instance_seed=seed)
    yield load_instance(ROOT/"examples/public/ft06.json"), dict(size=6, machines=6, structure="FT06", instance_seed=None)


def study_reference(problem, design, config):
    if design["structure"] == "FT06":
        saved = json.loads((ROOT/"examples/public/ft06_reference.json").read_text())
        ref = saved["reference"]
        if saved["instance_sha256"] != instance_hash(problem) or ref["solver"]["status"] != "OPTIMAL":
            raise ValueError("public reference belongs to a different instance or lacks an optimum")
        if validate_schedule(problem, ref["solver"]["schedule"]) != ref["value"] or ref["solver"]["best_bound"] != ref["value"]:
            raise ValueError("recorded FT06 witness and bound must agree")
        return ref
    started = time.perf_counter()
    ref = reference_for(problem)
    if problem.kind == "tsp" and ref["kind"] == "lower_bound":
        seeds = [901, 902, 903]
        pool = [tsp.simulated_annealing(problem, config["reference_budget"], s) for s in seeds]
        best = min(pool, key=lambda result: result.objective)
        ref = dict(kind="best_known_feasible", label="Best tour in a separate three-seed reference search",
                   value=problem.evaluate(best.solution), solution=best.solution, lower_bound=ref["value"],
                   method="simulated_annealing", budget_per_seed=config["reference_budget"], seeds=seeds,
                   pool_objectives=[r.objective for r in pool])
    ref["elapsed_seconds"] = time.perf_counter()-started
    return ref


def paired_comparisons(cases, comparisons):
    groups = defaultdict(list)
    for case in cases:
        design = case["metadata"]["design"]
        group = (case["instance"]["kind"], design["structure"], design["size"], design.get("capacity_fraction"),
                 design.get("machines"), case["reference"]["kind"])
        means = {r["algorithm"]: r["mean_gap_percent"] for r in case["summary"]}
        for factor, base, change in comparisons[group[0]]["pairs"]:
            # One paired observation per instance after averaging its solver seeds.
            groups[group+(factor, base, change)].append(means[base]-means[change])
    keys = ["problem", "structure", "size", "capacity_fraction", "machines", "reference_kind", "factor", "base", "variant"]
    for group, values in groups.items():
        yield dict(zip(keys, group), instances=len(values), mean_gain_pp=statistics.mean(values),
                   median_gain_pp=statistics.median(values), min_gain_pp=min(values), max_gain_pp=max(values),
                   better=sum(v > 1e-10 for v in values), tied=sum(abs(v) <= 1e-10 for v in values),
                   worse=sum(v < -1e-10 for v in values))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT/"configs/fast.json")
    parser.add_argument("--out", type=Path, default=ROOT/"outputs/study")
    parser.add_argument("--dashboard", type=Path, help="optional offline HTML path")
    parser.add_argument("--compact", action="store_true", help="gzip the full JSON and omit the redundant run CSV")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    comparisons = comparison_plan()
    started = time.perf_counter()
    cases = []
    for problem, design in instances(config):
        ref = study_reference(problem, design, config)
        # A load bound may be unattainable. Use a declared 10% allowance for that stratum.
        target = ref["value"] * (1.10 if ref["kind"] == "lower_bound" else 1.0)
        case = run_experiment(problem, config["budget"], config["solver_seeds"],
                              variants=comparisons[problem.kind]["variants"], reference=ref, target=target)
        case["metadata"].update(suite=config["name"], phase="evaluation", design=design, pairs=comparisons[problem.kind]["pairs"],
                                source="Fisher–Thompson FT06 via OR-Tools v9.12" if design["structure"] == "FT06" else "Structured synthetic generator")
        cases.append(case)
    args.out.mkdir(parents=True, exist_ok=True)
    bundle = dict(schema_version=2, cases=cases)
    if args.compact:
        with gzip.open(args.out/"results.json.gz", "wt", encoding="utf-8") as stream:
            json.dump(bundle, stream, separators=(",", ":"), allow_nan=False)
    else:
        (args.out/"results.json").write_text(json.dumps(bundle, separators=(",", ":"), allow_nan=False))
        export_csv(cases, args.out/"runs.csv")
    pairs = list(paired_comparisons(cases, comparisons))
    with (args.out/"paired.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(pairs[0]))
        writer.writeheader()
        writer.writerows(pairs)
    if args.dashboard:
        save_dashboard(cases, args.dashboard)
    runs = [r for c in cases for r in c["runs"]]
    manifest = dict(configuration=config, cases=len(cases), runs=len(runs), candidate_scores=sum(r["evaluations"] for r in runs),
                    solver_seconds=sum(r["elapsed_seconds"] for r in runs), elapsed_seconds=time.perf_counter()-started,
                    python=sys.version.split()[0], platform=cases[0]["metadata"]["platform"])
    if sys.platform == "darwin" or sys.platform.startswith("linux"):
        import resource
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        manifest["peak_process_mib"] = round(rss/(1024**2 if sys.platform == "darwin" else 1024), 1)
    (args.out/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
