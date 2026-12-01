"""Generate readable inline teaching cells from the tested implementation."""
import ast
import json
from pathlib import Path
import textwrap

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT/'combinatorial_opt'
CELLS = []
RENAMES = {
    'tsp': {'random_search':'tsp_random_search', 'simulated_annealing':'tsp_annealing'},
    'knapsack': {'random_search':'knapsack_random_search', 'simulated_annealing':'knapsack_annealing'},
    'scheduling': {'random_search':'jobshop_random_search', 'simulated_annealing':'jobshop_annealing'},
}

class TeachingNames(ast.NodeTransformer):
    def __init__(self, module): self.mapping = RENAMES.get(module, {})
    def visit_Name(self, node):
        return ast.copy_location(ast.Name(id=self.mapping.get(node.id,node.id),ctx=node.ctx),node)
    def visit_FunctionDef(self, node):
        node.name = self.mapping.get(node.name,node.name)
        return self.generic_visit(node)
    def visit_Attribute(self, node):
        if isinstance(node.value,ast.Name) and node.value.id in ('tsp','knapsack','scheduling'):
            return ast.copy_location(ast.Name(id=RENAMES.get(node.value.id,{}).get(node.attr,node.attr),ctx=node.ctx),node)
        return self.generic_visit(node)

def md(text):
    CELLS.append(dict(cell_type='markdown',metadata={},source=textwrap.dedent(text).strip()))

def code(text):
    CELLS.append(dict(cell_type='code',metadata={},source=textwrap.dedent(text).strip(),execution_count=None,outputs=[]))

def definitions(module, *names):
    tree = ast.parse((PACKAGE/(module+'.py')).read_text())
    selected = [node for node in tree.body if isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names]
    assert len(selected)==len(names),(module,names)
    transformed = [TeachingNames(module).visit(node) for node in selected]
    code('\n\n'.join(ast.unparse(ast.fix_missing_locations(node)) for node in transformed))

md('''# Build Combinatorial Opt, step by step
**From a valid solution to a reproducible optimization experiment.**

We will build a small Python application for three discrete problems: a closed route through cities, a selection of items under a capacity limit, and operations sharing machines. You will implement exact algorithms, constructive heuristics, local search and population-based search, then measure them using the same experiment contract.

This notebook contains the actual implementations inline. You can run it independently of the source repository. Read an explanation, predict the outcome, run the code, and inspect what changed. Functions have descriptive prefixes where multiple problems use the same algorithm name.

**Prerequisites:** Python functions, loops, lists and dictionaries. Suggested route: sections 1–7 first, then the other problems, then the experiment app. The default run uses small synthetic instances and finishes without network access, credentials or background services.''')
md('''## 1. Prepare a reproducible workspace
Install once in your terminal: `python -m pip install jupyterlab matplotlib nbformat`. Launch with `python -m jupyterlab` and open this notebook. Alternatively, install the repository with `python -m pip install -e ".[learn]"`.

Use **Restart Kernel and Run All** to check the whole build. Output goes into a new directory each run, preserving previous experiments. We use local random-number generators: an instance seed makes the problem, while a solver seed controls the search. Timing may vary even when solutions match.''')
code(r'''from collections import Counter
from dataclasses import dataclass, field, asdict
from itertools import combinations, permutations
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import csv, hashlib, io, json, math, platform, random, statistics, sys, threading, time, uuid
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from IPython.display import display, SVG, HTML

__version__ = "0.1.0"
RUN_DIR = Path.cwd() / "notebook_output" / "combinatorial_opt" / ("run_" + uuid.uuid4().hex[:8])
RUN_DIR.mkdir(parents=True, exist_ok=False)

def show_figure(figure, filename):
    path = RUN_DIR / filename
    figure.savefig(path, format="svg", bbox_inches="tight")
    display(SVG(data=path.read_text()))
    plt.close(figure)

print("Ready. Core optimization code uses only Python's standard library.")''')
md('''## 2. Define the problem before choosing an algorithm
A TSP solution is a permutation of all city indices. Its cost includes the edge returning from the last city to the first. Here the cost is Euclidean distance; later we import the explicitly different TSPLIB `EUC_2D` convention.

Feasibility is a contract, not a penalty we quietly ignore. Reject malformed tours, invalid numbers and unsupported metrics before comparing costs.''')
definitions('problems','integer','permutation')
definitions('problems','TSP')
code(r'''square = TSP(((0, 0), (1, 0), (1, 1), (0, 1)), name="Unit square")
perimeter = [0, 1, 2, 3]
crossed = [0, 2, 1, 3]
print("Perimeter:", square.evaluate(perimeter))
print("Crossed route:", round(square.evaluate(crossed), 4))
assert square.evaluate(perimeter) == 4
# Predict: what breaks if the closing edge is omitted? Why is [0, 1, 1, 3] invalid?''')
md('''## 3. Count search work consistently
An evaluation means one complete feasible candidate scored by the problem. Initialization counts. Repair, distance lookups, crossover and sorting take time but do not count as complete objective evaluations. Consequently equal evaluation budgets are **not equal runtime budgets**; we report both.

The incumbent is the best solution found anywhere in the search. The current state can get worse during annealing or tabu search, but the incumbent must never deteriorate. Save improvement events plus the final evaluation count, rather than storing every candidate.''')
definitions('core','Result','Search','exact_result')
md('''## 4. Establish simple baselines
Nearest neighbor repeatedly visits the closest unvisited city, breaking ties by index. It evaluates just one constructed tour. Random search spends its budget on independent tours. 2-opt reverses segments and accepts the first improvement; it restarts its scan after each accepted move.

A 2-opt local optimum only says no tested reversal improves this tour. It does not prove global optimality. The full-tour cost evaluation here favors readability over a faster constant-time edge-delta implementation.''')
definitions('tsp','nearest_tour','nearest_neighbor')
definitions('tsp','reverse_segment','random_search','two_opt')
code(r'''rng = random.Random(7)
route_problem = TSP(tuple((rng.uniform(0,100), rng.uniform(0,100)) for _ in range(10)), name="Ten-city teaching route")
nearest = nearest_neighbor(route_problem, budget=600)
local = two_opt(route_problem, budget=600)
random_result = tsp_random_search(route_problem, budget=600, seed=0)
for result in [nearest, random_result, local]:
    print(f"{result.algorithm:20} distance={result.objective:8.2f} evaluations={result.evaluations:4} stop={result.stop_reason}")
assert local.objective <= nearest.objective
fig, axes = plt.subplots(1, 2, figsize=(10,4))
for ax, result in zip(axes, [nearest, local]):
    closed = result.solution + result.solution[:1]
    ax.plot([route_problem.points[i][0] for i in closed], [route_problem.points[i][1] for i in closed], "o-", color="#4356c9")
    ax.set_title(f"{result.algorithm}: {result.objective:.2f}")
    ax.set_aspect("equal")
show_figure(fig, "01_route_improvement.svg")''')
md('''## 5. Anchor small instances with Held–Karp
Let $D(S,j)$ be the shortest path starting at city 0, visiting the cities in subset $S$, and ending at $j$. Then

$$D(S,j)=\\min_{k\\in S\\setminus\\{j\\}} [D(S\\setminus\\{j\\},k)+d_{kj}].$$

The base case is $D(\\{j\\},j)=d_{0j}$. Close the cycle with $\\min_j D(S,j)+d_{j0}$. Bit masks represent subsets, and parent pointers reconstruct the tour. Complexity is $O(n^2 2^n)$ time and $O(n2^n)$ memory; the application caps this solver at 16 cities.

This exact reference runs **outside heuristic budgets**. Its DP transitions are work units, not complete-tour evaluations; do not compare its evaluation count with search methods.''')
definitions('tsp','held_karp')
code(r'''exact = held_karp(route_problem)
print("Proven optimum:", round(exact.objective, 4))
print("2-opt optimality gap: %.2f%%" % (100*(local.objective-exact.objective)/exact.objective))
assert local.objective >= exact.objective-1e-9
# A separate exhaustive check is affordable on four cities.
brute_square = min(square.evaluate([0]+list(tail)) for tail in permutations(range(1,4)))
assert held_karp(square).objective == brute_square''')
md('''## 6. Escape local traps with simulated annealing
For minimization, a worsening change of $\\Delta$ is accepted with probability $\\exp(-\\Delta/T)$. Improvements are always accepted. Temperature declines geometrically with the fraction of the evaluation budget consumed. Early exploration gradually becomes more selective.

We separate the generic acceptance rule from each problem's representation and neighborhood. For TSP, the neighbor reverses a segment. The default initial temperature scales with mean distance; it is a heuristic setting, not an optimal tuning result.''')
definitions('core','anneal')
definitions('tsp','simulated_annealing')
code(r'''annealed = tsp_annealing(route_problem, budget=600, seed=0)
assert annealed.objective <= nearest.objective
assert all(a["best"] >= b["best"] for a,b in zip(annealed.history, annealed.history[1:]))
print("Annealing incumbent:", round(annealed.objective,4), "from", annealed.evaluations, "evaluations")
# Exercise: change temperature, keeping the instance, seed and budget fixed. Then repeat across seeds.''')
md('''## 7. Search with populations and memory
**Genetic algorithm:** keep a population of valid tours, select parents by tournaments, preserve a contiguous segment with order crossover, fill remaining positions from the other parent, and sometimes reverse a segment. Elitism carries forward one scored individual without charging another evaluation.

Fixing city 0 at the front removes equivalent rotations. Every child must still be a permutation; ordinary bit-string crossover would break this invariant.''')
definitions('tsp','order_crossover')
definitions('tsp','genetic_algorithm')
md('''**Ant colony:** each ant constructs a tour. The next city is sampled with weight $\\tau_{ij}^{\\alpha}(1/d_{ij})^{\\beta}$. Pheromone evaporates, then every ant deposits inverse-tour-length reinforcement. This is a simple Ant System variant, not MAX–MIN Ant System or a production routing solver.

Log weights stabilize sampling. A small positive distance floor supports coincident cities; bounded pheromone prevents numerical overflow. The nearest-neighbor incumbent is included in initialization, just as in the other guided TSP methods.''')
definitions('tsp','ant_colony')
md('''**Tabu search:** sample swap moves, choose the best admissible neighbor even if it is worse, and forbid recently swapped city pairs for a short tenure. An aspiration rule permits a forbidden move when it improves the global incumbent. All scored candidates consume the budget, including forbidden ones inspected for aspiration.

This implementation uses a sampled swap neighborhood, unlike the reversal neighborhood of 2-opt and annealing. Algorithm comparisons include these design choices; they do not isolate only the acceptance rule.''')
definitions('tsp','tabu_search')
code(r'''TSP_METHODS = dict(nearest_neighbor=nearest_neighbor, random_search=tsp_random_search, two_opt=two_opt,
                   simulated_annealing=tsp_annealing, genetic_algorithm=genetic_algorithm,
                   ant_colony=ant_colony, tabu_search=tabu_search)
for name, solve in TSP_METHODS.items():
    result = solve(route_problem, budget=600, seed=2)
    assert sorted(result.solution) == list(range(len(route_problem.points)))
    assert result.evaluations <= 600
    print(f"{name:22} {result.objective:8.2f}")''')
md('''## 8. Transfer the ideas to 0/1 knapsack
Select or omit each item to maximize total value while respecting capacity. We support positive integer weights, nonnegative integer values and integer capacity. A value/weight greedy rule is a useful baseline, but it can fail because items are indivisible.

For stochastic search, repair drops low-density selected items until the solution is feasible. Repair is deterministic and introduces a search bias; all returned candidates are feasible before scoring.''')
definitions('problems','Knapsack')
definitions('knapsack','greedy_selection','repair','greedy','random_search')
md('''The exact DP uses the best value for each prefix of items and each integer capacity. Its recurrence chooses between omitting item $i$ and taking it once. Reading from the previous row prevents accidentally turning this into unbounded knapsack. Reconstruction recovers a concrete item selection.

Time and memory are $O(nC)$ here. This is **pseudo-polynomial**, because capacity is a numeric magnitude rather than the number of input bits. We cap the table at two million cells.''')
definitions('knapsack','dynamic_programming')
code(r'''trap = Knapsack((10,20,30), (60,100,120), 50, name="Greedy counterexample")
greedy_result, dp_result = greedy(trap), dynamic_programming(trap)
print("Greedy:", greedy_result.solution, "value", greedy_result.objective)
print("Exact: ", dp_result.solution, "value", dp_result.objective)
assert greedy_result.objective == 160 and dp_result.objective == 220
# Predict: why does the highest value/weight item prevent the best pair?''')
definitions('knapsack','simulated_annealing')
md('''## 9. Schedule operations sharing machines
Each job contains ordered `(machine, duration)` operations. An operation cannot start before its predecessor finishes, and a machine handles one operation at a time. The objective is **makespan**, the time the last operation completes.

Represent a candidate as job IDs with multiplicity: the kth occurrence of job j schedules that job's kth operation. A serial decoder appends the operation after both its job and its machine become available. Swapping tokens preserves multiplicities and feasibility. This simple decoder does not insert work into earlier machine gaps.

A lower bound is the maximum of all job durations and all machine workloads. It may be below the true optimum. A positive gap to this bound is **not** a measured optimality gap.''')
definitions('problems','JobShop')
definitions('scheduling','dispatch_order','job_order','shortest_processing_time')
definitions('scheduling','random_search','simulated_annealing')
code(r'''schedule_problem = JobShop((((0,3),(1,2)), ((1,2),(0,4)), ((0,2),(1,3))), name="Three-job workshop")
scheduled = jobshop_annealing(schedule_problem, budget=500, seed=0)
print("Makespan:", scheduled.objective, "lower bound:", schedule_problem.lower_bound())
for operation in schedule_problem.decode(scheduled.solution):
    print(operation)
assert scheduled.objective >= schedule_problem.lower_bound()
# Exercise: check both job precedence and machine non-overlap, not only makespan.''')
md('''## 10. Build an experiment contract
Now assemble the same components into a reusable harness. Every result records its instance hash, algorithm settings, solver seed, objective, evaluations, runtime, stopping reason and convergence history.

For minimization, reference gap is $100(f-r)/|r|$; for maximization it is $100(r-f)/|r|$. If the reference is zero and the solution is nonzero, percentage gap is undefined. A proven optimum and a relaxation bound are explicitly labeled. Above the exact-solver limits, we use an MST lower bound for TSP or a fractional-knapsack upper bound.

Deterministic baselines run once; repeating them with arbitrary seed labels would not add independent evidence. Stochastic algorithms use the same list of seeds, but that does not mean they consume identical random events.''')
definitions('problems','problem_from_dict','demo_problem')
code(r'''REGISTRY = dict(tsp=TSP_METHODS,
    knapsack=dict(greedy=greedy, random_search=knapsack_random_search, simulated_annealing=knapsack_annealing),
    jobshop=dict(job_order=job_order, shortest_processing_time=shortest_processing_time,
                 random_search=jobshop_random_search, simulated_annealing=jobshop_annealing))
DETERMINISTIC = {"nearest_neighbor", "two_opt", "greedy", "job_order", "shortest_processing_time"}''')
definitions('experiment','reference_for','gap_percent','run_experiment')
code(r'''case_tsp = run_experiment(route_problem, budget=800, seeds=[0,1,2])
case_knapsack = run_experiment(demo_problem("knapsack",24), budget=800, seeds=[0,1,2])
case_jobshop = run_experiment(demo_problem("jobshop",6), budget=800, seeds=[0,1,2])
cases = [case_tsp, case_knapsack, case_jobshop]
for case in cases:
    print("\n" + case["instance"]["name"] + " · " + case["reference"]["kind"])
    for row in case["summary"]:
        print(f'{row["algorithm"]:25} mean={row["mean"]:8.2f} sd={row["stdev"]:6.2f} n={row["runs"]}')''')
md('''## 11. Inspect trajectories and variability
Convergence traces are step functions: the best known value changes only after an evaluation finds an improvement. A method that stops early does not consume imaginary evaluations afterward. The exact reference is a separate horizontal guide, not a heuristic trajectory.

Means and sample standard deviations describe these seeds on **this instance**. They do not establish a ranking across problem families. Deterministic rows have one run and displayed SD zero; that does not express certainty about performance on other instances.''')
code(r'''fig, axes = plt.subplots(1,2,figsize=(12,4))
for result in case_tsp["runs"]:
    if result["seed"] == 0:
        axes[0].step([p["evaluations"] for p in result["history"]], [p["best"] for p in result["history"]], where="post", label=result["algorithm"])
axes[0].axhline(case_tsp["reference"]["value"], color="black", linestyle="--", label="exact optimum")
axes[0].set(xlabel="Complete evaluations", ylabel="Best distance", title="Search progress · seed 0")
axes[0].legend(fontsize=7)
rows = case_tsp["summary"]
axes[1].barh([r["algorithm"] for r in rows], [r["mean"] for r in rows], xerr=[r["stdev"] for r in rows], color="#4356c9", alpha=.8)
axes[1].set(xlabel="Mean distance ± sample SD", title="Variability across solver seeds")
fig.tight_layout()
show_figure(fig, "02_comparison.svg")''')
md('''## 12. A small tuning experiment without moving the goalposts
Try three initial temperatures with identical budgets and seeds. This is a learning exercise on a training instance, not a statistically decisive experiment. If you choose settings from these results, evaluate them on separate instance seeds rather than reporting the tuning instance as unbiased evidence.''')
code(r'''tuning = []
for temperature in [1.0, 10.0, 100.0]:
    values = [tsp_annealing(route_problem, budget=400, seed=seed, temperature=temperature).objective for seed in [0,1,2]]
    tuning.append(dict(temperature=temperature, mean=statistics.mean(values), stdev=statistics.stdev(values)))
display(tuning)
held_out = run_experiment(demo_problem("tsp",10,seed=29), budget=400, seeds=[0,1,2],
                         algorithms=["two_opt","simulated_annealing"])
print("Held-out instance:", held_out["instance"]["name"])
# Exercise: explicitly pass your chosen temperature in parameters before drawing a tuning conclusion.''')
md('''## 13. Bring your own instance
JSON supports all three problem types. A small TSPLIB importer supports only symmetric `TYPE: TSP`, `EDGE_WEIGHT_TYPE: EUC_2D`, with node IDs 1..n. That metric rounds distance with `floor(d + 0.5)`, not Python's bankers rounding. ATSP, GEO, ATT and explicit matrices are rejected rather than silently misinterpreted.

The tiny text below is original synthetic data, not a downloaded benchmark. Real benchmark comparisons should identify the dataset, metric, known optimum or bound, and any preprocessing.''')
definitions('io','read_tsplib','load_instance')
code(r'''tiny_tsplib = "NAME: round-trip-demo\nTYPE: TSP\nDIMENSION: 2\nEDGE_WEIGHT_TYPE: EUC_2D\nNODE_COORD_SECTION\n1 0 0\n2 2.5 0\nEOF"
imported = read_tsplib(tiny_tsplib)
assert imported.evaluate([0,1]) == 6
instance_path = RUN_DIR/"custom_instance.json"
instance_path.write_text(json.dumps(route_problem.to_dict(), indent=2))
assert load_instance(instance_path).evaluate(nearest.solution) == nearest.objective
print("JSON and TSPLIB import checks passed.")''')
md('''## 14. Preserve evidence and build the viewer
Export the full experiment JSON, including seeds, settings and traces. Export one CSV row per search run for analysis in another tool. CSV excludes the exact reference's runtime from heuristic runtime; reference metadata remains explicit.

Next, the entire HTML/CSS/JavaScript viewer is included as editable source. It draws the route, selected items or machine schedule, and plots progress and summary statistics. It has no CDN dependencies. Static files browse saved results; the local Python server enables new experiments.''')
definitions('io','save_bundle','export_csv')
code(r'''save_bundle(cases, RUN_DIR/"results.json")
export_csv(cases, RUN_DIR/"runs.csv")
print("Saved results.json and runs.csv")''')
html = (PACKAGE/'web/index.html').read_text()
assert "'''" not in html
code("# Edit the layout or visual encoding here, then rerun the rendering cells.\nDASHBOARD_TEMPLATE = r'''" + html + "'''")
render = (PACKAGE/'report.py').read_text()
render = render[render.index('def render_dashboard'):]
render = render.replace('(Path(__file__).parent / "web" / "index.html").read_text(encoding="utf-8")', 'DASHBOARD_TEMPLATE')
code(render)
code(r'''dashboard_path = save_dashboard(cases, RUN_DIR/"dashboard.html")
print("Saved dashboard.html. Open it in your browser for the full interactive viewer.")
# Trusted Jupyter frontends can show the same offline page inside an iframe.
import html as html_escape
display(HTML('<iframe title="Optimization experiment viewer" style="width:100%;height:720px;border:1px solid #ddd;border-radius:10px" srcdoc="'+html_escape.escape(dashboard_path.read_text(), quote=True)+'"></iframe>'))''')
md('''## 15. Add a local experiment server
The server exposes the same viewer at `/` and a bounded `POST /api/run` endpoint. Work is serialized so rapid clicks cannot run concurrent CPU-heavy experiments. The browser can generate synthetic instances, run the algorithms and download each experiment as JSON. Use the CLI for custom JSON/TSPLIB instances and larger benchmark sweeps.

The next cell defines the server but does not start one. Set the flag in the following cell only when you want a local app. Binding to `127.0.0.1` keeps this a local teaching tool; it is not a production deployment.''')
definitions('server','make_server')
code(r'''START_LOCAL_APP = False
if START_LOCAL_APP:
    local_server = make_server(cases, port=8767)
    server_thread = threading.Thread(target=local_server.serve_forever, daemon=True)
    server_thread.start()
    print("Open http://127.0.0.1:8767")
else:
    print("Local server remains off; the notebook runs without background services.")
# To stop a server you started: local_server.shutdown(); local_server.server_close()''')
md('''## 16. Graduate from notebook to package
The repository organizes these definitions into `problems.py`, `core.py`, per-problem algorithms, `experiment.py`, import/export, the viewer and CLI. The functions above were generated from the tested package source, with a few names prefixed to coexist in one notebook namespace.

If the package is available, compare notebook results with it. The notebook remains self-contained when it is absent. Exact-solver enumeration checks, budget accounting, representation invariants and API/browser tests belong in the test suite; benchmark scores alone are not correctness tests.''')
code(r'''import importlib.util
if importlib.util.find_spec("combinatorial_opt"):
    from combinatorial_opt import tsp as packaged_tsp
    from combinatorial_opt.problems import TSP as PackagedTSP
    packaged_problem = PackagedTSP(route_problem.points)
    packaged_result = packaged_tsp.simulated_annealing(packaged_problem, budget=600, seed=0)
    assert packaged_result.solution == annealed.solution
    assert packaged_result.history == annealed.history
    print("Package cross-check passed.")
else:
    print("Standalone notebook: all algorithms were built in the cells above.")
assert len(cases) == 3 and all(c["runs"] for c in cases)
assert START_LOCAL_APP is False or server_thread.is_alive()
print("Completed the build: models → solvers → experiments → exports → viewer → local app.")''')
md('''## Continue experimenting
1. Find a TSP seed where nearest neighbor and 2-opt differ substantially. Explain the moves geometrically.
2. Compare annealing schedules across at least five instance seeds, preserving all individual runs.
3. Replace full TSP evaluations with edge deltas, but define a new accounting contract before comparing budgets.
4. Add a third knapsack move and quantify how the repair rule changes exploration.
5. Implement gap insertion in the job-shop decoder and re-check feasibility independently.
6. Add OR-Tools as an optional reference. Record solver status and time limit; `FEASIBLE` does not mean `OPTIMAL`.

**Scope:** this release implements symmetric Euclidean TSP, 0/1 knapsack and non-preemptive job-shop scheduling. CVRP, graph coloring, 3-opt, ALNS, branch-and-bound, and OR-Tools integration are future extensions, not implemented features. Timing measurements are educational and machine-dependent.

**Primary reference material:** [Google OR-Tools TSP guide](https://developers.google.com/optimization/routing/tsp), [Google job-shop modeling guide](https://developers.google.com/optimization/scheduling/job_shop), and [Reinelt's TSPLIB95 format specification](https://www.or.uni-bonn.de/lectures/ws17/co_exercises/programming/tsp/tsp95.pdf). These clarify problem contracts and interchange formats; the Python algorithms here are implemented directly for learning.''')

for i, cell in enumerate(CELLS):
    cell['id'] = f'lesson-{i+1:03}'
notebook = dict(cells=CELLS, metadata=dict(kernelspec=dict(display_name='Python 3 (ipykernel)',language='python',name='python3'),language_info=dict(name='python',version='3.10')),nbformat=4,nbformat_minor=5)
output = ROOT/'Build_Combinatorial_Opt_Step_by_Step.ipynb'
output.write_text(json.dumps(notebook,indent=1,ensure_ascii=False)+'\n')
print('Created',output.name,'with',sum(c['cell_type']=='code' for c in CELLS),'code cells and',sum(c['cell_type']=='markdown' for c in CELLS),'explanations')
