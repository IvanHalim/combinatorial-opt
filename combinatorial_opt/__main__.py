import argparse
import json
from pathlib import Path
from .experiment import run_experiment
from .io import load_instance, load_bundle, save_bundle, export_csv
from .problems import demo_problem
from .instances import structured_problem
from .report import save_dashboard
from .server import serve


def demo_cases(budget=1000):
    return [run_experiment(demo_problem(kind, size), budget) for kind, size in [("tsp", 12), ("knapsack", 24), ("jobshop", 6)]]


def write_outputs(cases, directory):
    directory = Path(directory)
    save_bundle(cases, directory/"results.json")
    export_csv(cases, directory/"runs.csv")
    save_dashboard(cases, directory/"dashboard.html")
    print(f"Saved {len(cases)} experiments to {directory.resolve()}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Implement, visualize and benchmark discrete optimization")
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="generate three reproducible demo experiments")
    demo.add_argument("--budget", type=int, default=1000)
    demo.add_argument("--out", default="outputs/demo")
    bench = sub.add_parser("benchmark", help="compare algorithms on one or several instances")
    bench.add_argument("--problem", choices=["tsp", "knapsack", "jobshop"], default="tsp")
    bench.add_argument("--size", type=int, default=12)
    bench.add_argument("--instance", help="custom JSON or EUC_2D .tsp file")
    bench.add_argument("--instance-seeds", default="7,11,19")
    bench.add_argument("--seeds", default="0,1,2,3,4")
    bench.add_argument("--budget", type=int, default=2000)
    bench.add_argument("--algorithms", help="comma-separated names; default all for the problem")
    bench.add_argument("--parameters", default="{}", help='JSON, e.g. {"simulated_annealing":{"temperature":20}}')
    bench.add_argument("--structure", help="uniform/clustered, uncorrelated/correlated or balanced/bottleneck")
    bench.add_argument("--capacity-fraction", type=float)
    bench.add_argument("--machines", type=int)
    bench.add_argument("--cp-sat-seconds", type=float, help="optional independent job-shop reference solve")
    bench.add_argument("--target", type=float, help="first-hit objective threshold; defaults to reference value")
    bench.add_argument("--out", default="outputs/benchmark")
    app = sub.add_parser("serve", help="local app with editable experiments")
    app.add_argument("--results", help="saved results.json; default generate demo")
    app.add_argument("--port", type=int, default=8767)
    report = sub.add_parser("report", help="render saved experiment JSON as offline HTML")
    report.add_argument("results")
    report.add_argument("--out", default="outputs/report.html")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            write_outputs(demo_cases(args.budget), args.out)
        elif args.command == "benchmark":
            seeds = [int(s) for s in args.seeds.split(",")]
            if (args.capacity_fraction is not None or args.machines is not None) and not args.structure:
                raise ValueError("choose a --structure for generator parameters")
            if args.instance and args.structure:
                raise ValueError("choose a custom instance or a generated structure")
            if args.instance:
                instances = [load_instance(args.instance)]
            elif args.structure:
                instances = [structured_problem(args.problem, args.size, int(s), args.structure,
                             capacity_fraction=args.capacity_fraction, machines=args.machines) for s in args.instance_seeds.split(",")]
            else:
                instances = [demo_problem(args.problem, args.size, int(s)) for s in args.instance_seeds.split(",")]
            algorithms = args.algorithms.split(",") if args.algorithms else None
            cases = [run_experiment(p, args.budget, seeds, algorithms, json.loads(args.parameters),
                                    target=args.target, cp_sat_seconds=args.cp_sat_seconds) for p in instances]
            write_outputs(cases, args.out)
        elif args.command == "serve":
            cases = load_bundle(args.results)["cases"] if args.results else demo_cases()
            serve(cases, args.port)
        else:
            cases = load_bundle(args.results)["cases"]
            save_dashboard(cases, args.out)
            print(f"Saved {args.out}")
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
