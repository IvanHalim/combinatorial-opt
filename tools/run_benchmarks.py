"""Generate measured multi-instance results and a fixed-budget size sweep."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from combinatorial_opt.experiment import run_experiment
from combinatorial_opt.problems import demo_problem
from combinatorial_opt.io import save_bundle, export_csv
from combinatorial_opt.report import save_dashboard


def main():
    cases=[]
    for kind,size in [('tsp',12),('knapsack',24),('jobshop',6)]:
        for seed in [7,11,19]:
            cases.append(run_experiment(demo_problem(kind,size,seed),budget=2000,seeds=[0,1,2,3,4]))
    save_bundle(cases,ROOT/'benchmarks/results.json')
    export_csv(cases,ROOT/'benchmarks/runs.csv')
    # The viewer includes the full nine-case benchmark, not fabricated scores.
    save_dashboard(cases,ROOT/'Combinatorial_Opt_Demo.html')
    scaling=[run_experiment(demo_problem('tsp',n,23),budget=1000,seeds=[0,1,2],
                           algorithms=['nearest_neighbor','two_opt','simulated_annealing']) for n in [8,12,20,40]]
    save_bundle(scaling,ROOT/'benchmarks/scaling.json')
    export_csv(scaling,ROOT/'benchmarks/scaling.csv')
    record=dict(status='completed',instances=len(cases),search_runs=sum(len(c['runs']) for c in cases),
                evaluation_budget=2000,solver_seeds=[0,1,2,3,4],instance_seeds=[7,11,19],
                scaling_sizes=[8,12,20,40],scaling_budget=1000,
                caveat='Synthetic instances; these measurements are not a general algorithm ranking. Bounds and exact optima are labeled separately.')
    (ROOT/'benchmarks/benchmark_manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record))

if __name__=='__main__':main()
