"""Reproduce the original nine anchor cases, the size sweep and the offline viewer."""
import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from combinatorial_opt.experiment import run_experiment
from combinatorial_opt.problems import demo_problem
from combinatorial_opt.io import save_bundle, export_csv
from combinatorial_opt.report import save_dashboard


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT/"benchmarks")
    parser.add_argument("--study", type=Path, default=ROOT/"benchmarks/study/results.json")
    parser.add_argument("--dashboard", type=Path, default=ROOT/"Combinatorial_Opt_Demo.html")
    args = parser.parse_args()
    cases = []
    for kind,size in [('tsp',12),('knapsack',24),('jobshop',6)]:
        for seed in [7,11,19]:
            case = run_experiment(demo_problem(kind,size,seed), budget=2000, seeds=[0,1,2,3,4])
            case["metadata"].update(source="Original synthetic benchmark", design=dict(instance_seed=seed, size=size, structure="demo"))
            cases.append(case)
    save_bundle(cases, args.out/'results.json')
    export_csv(cases, args.out/'runs.csv')
    study = json.loads(args.study.read_text())["cases"]
    save_dashboard(study+cases, args.dashboard)
    scaling = [run_experiment(demo_problem('tsp',n,23), budget=1000, seeds=[0,1,2],
               algorithms=['nearest_neighbor','two_opt','simulated_annealing']) for n in [8,12,20,40]]
    save_bundle(scaling, args.out/'scaling.json')
    export_csv(scaling, args.out/'scaling.csv')
    record = dict(instances=len(cases), search_runs=sum(len(c['runs']) for c in cases), evaluation_budget=2000,
                  solver_seeds=[0,1,2,3,4], instance_seeds=[7,11,19], scaling_sizes=[8,12,20,40], scaling_budget=1000,
                  scaling_runs=sum(len(c['runs']) for c in scaling), dashboard_cases=len(study)+len(cases))
    (args.out/'benchmark_manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record))


if __name__ == '__main__':
    main()
