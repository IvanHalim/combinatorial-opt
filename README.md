# combinatorial-opt

Implementation and benchmarking of exact, heuristic, and metaheuristic algorithms for combinatorial optimization.

A learning project you can build step by step: define a valid solution, implement a solver, measure its behavior, then explore results in a local application. Core algorithms, CLI, and server use only Python's standard library. No API key or external service is required.

Start with **[Build_Combinatorial_Opt_Step_by_Step.ipynb](Build_Combinatorial_Opt_Step_by_Step.ipynb)**: 43 executable cells and 21 explanation sections, with actual algorithm definitions inline, prediction exercises, charts, exports, and the application source. It also runs independently of the package.

Open **[Combinatorial_Opt_Demo.html](Combinatorial_Opt_Demo.html)** for an immediate interactive view of the recorded benchmarks. It is an offline results viewer; start the Python app to compute new experiments.

## Implemented in v0.1

| Problem | Exact reference | Baselines and search algorithms |
| --- | --- | --- |
| Symmetric Euclidean TSP | Held–Karp, up to 16 cities | Nearest neighbor, random search, 2-opt, simulated annealing, genetic algorithm, ant colony, tabu search |
| 0/1 knapsack | Integer-capacity dynamic programming | Value/weight greedy, random search with repair, simulated annealing with repair |
| Non-preemptive job-shop scheduling | Job/machine-load lower bound, **not an exact solver** | Job-order dispatch, shortest-processing-time priority, random operation sequence, simulated annealing |

The dashboard shows routes, item selections, machine schedules, convergence, seed variability, evaluation counts and runtimes. Every experiment retains the instance, SHA-256 fingerprint, algorithm parameters, seeds, solutions, history and reference type. Custom instances use JSON; TSP also accepts a deliberately limited TSPLIB `EUC_2D` format.

## Run locally

Requires Python 3.10 or newer. Extract the ZIP, open a terminal in `combinatorial-opt`, then create a virtual environment:

```bash
python -m venv .venv
```

Activate it using the command for your shell:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Install and start:

```bash
python -m pip install -e ".[learn,dev]"
python -m combinatorial_opt serve
```

Open **http://127.0.0.1:8767**. Choose a problem, size, instance seed, evaluation budget and number of solver seeds. Click **Run comparison**. Select algorithm rows and seed controls to inspect solutions. Use **Download experiment JSON** to preserve a new run; browser-added results are not retained after reloading the page.

For the walkthrough, use another activated terminal:

```bash
python -m jupyterlab Build_Combinatorial_Opt_Step_by_Step.ipynb
```

Choose the virtual environment's Python kernel, then **Restart Kernel and Run All**. The notebook writes a new directory under `notebook_output/combinatorial_opt/` each run. Its optional server flag defaults to false, so it completes without leaving background services running. Open its exported HTML in a browser if your notebook frontend does not display the embedded iframe.

If you only want the CLI/app, `python -m pip install -e .` installs no runtime dependencies. Use `serve --port 8768` if 8767 is occupied. Stop the server with Ctrl+C. This is a loopback-only educational server, not a production web deployment.

## CLI experiments

Generate three quick demo experiments and all outputs:

```bash
python -m combinatorial_opt demo --budget 1000 --out outputs/demo
python -m combinatorial_opt serve --results outputs/demo/results.json
```

Compare methods over multiple problem instances and solver seeds:

```bash
python -m combinatorial_opt benchmark --problem tsp --size 12 --instance-seeds 7,11,19 --seeds 0,1,2,3,4 --budget 2000 --out outputs/tsp
python -m combinatorial_opt benchmark --problem knapsack --size 24 --out outputs/knapsack
python -m combinatorial_opt benchmark --problem jobshop --size 6 --out outputs/scheduling
```

Use a custom instance and a subset of algorithms:

```bash
python -m combinatorial_opt benchmark --instance examples/tsp_square.json --algorithms nearest_neighbor,two_opt,simulated_annealing --seeds 0,1,2 --budget 500 --out outputs/custom
python -m combinatorial_opt benchmark --instance examples/synthetic_euc2d.tsp --budget 500 --out outputs/tsplib
python -m combinatorial_opt report outputs/custom/results.json --out outputs/custom_report.html
```

Every benchmark directory contains `results.json`, `runs.csv`, and `dashboard.html`. The Python API supports parameter studies without shell-quoting complications:

```python
from combinatorial_opt.problems import demo_problem
from combinatorial_opt.experiment import run_experiment

problem = demo_problem("tsp", size=12, seed=7)
case = run_experiment(
    problem, budget=2000, seeds=[0, 1, 2, 3, 4],
    algorithms=["two_opt", "simulated_annealing", "genetic_algorithm"],
    parameters={
        "simulated_annealing": {"temperature": 20.0, "cooling_end": 0.001},
        "genetic_algorithm": {"population": 40, "mutation_rate": 0.25},
    },
)
print(case["summary"])
```

CLI `--parameters` accepts the same mapping as a JSON string; quoting depends on your shell. Unknown algorithm names and parameters fail explicitly.

## How to read the comparison

- **Evaluation budget:** complete feasible-solution objective evaluations, including initialization. Every scored tabu candidate counts. Reused elite scores do not. Repair, construction, sorting, and distance queries consume runtime but are not full objective evaluations. Equal budgets therefore do not imply equal CPU work.
- **Initialization:** guided TSP methods start with the same nearest-neighbor incumbent; GA adds random tours and ACO constructs new tours. Random search uses independent random permutations. Knapsack annealing starts with greedy; scheduling annealing starts with its SPT priority order.
- **Early stopping:** constructive baselines finish after one evaluation; 2-opt stops when its full neighborhood is exhausted. The curves stop at work actually used, not the budget cap.
- **References:** TSP uses Held–Karp through 16 cities and an MST lower bound above that. Knapsack uses DP up to two million cells, then a fractional upper bound. Scheduling uses a load lower bound. The UI and exports distinguish exact optima from bounds.
- **Gaps:** a gap to a bound is not a known gap to the optimum. A zero-valued reference makes nonzero percentage gaps undefined. Floating-point comparisons have finite precision.
- **Randomness:** separate instance and solver seeds. Deterministic baselines run once; stochastic rows summarize independent solver seeds with mean, median, sample SD and best. A one-run SD of zero is a display convention, not a claim of certainty.
- **Runtime:** measured with `perf_counter` around each solver, including its setup. Exact-reference computation is separately timed. Hardware, Python version, order and system load affect runtimes; these are not isolated microbenchmarks.
- **No universal winner:** compare several instances and sizes. Keep tuning and evaluation instances separate. Do not aggregate raw distances, values and makespans into one meaningful-looking score.

## Instance formats

See the three JSON examples. Indices are zero-based. Names are labels only.

| Kind | Required data | Supported assumptions |
| --- | --- | --- |
| `tsp` | `points`: x/y pairs | 2–200 points; symmetric closed tour; `metric` is `euclidean` or `EUC_2D` |
| `knapsack` | `weights`, `values`, `capacity` | 1–500 items; positive integer weights, nonnegative integer values/capacity; take each item at most once |
| `jobshop` | `jobs`: sequences of `[machine, duration]` | Ordered operations; positive integer durations; non-preemptive; no release dates, setups, alternative machines, or due dates |

Generated demos have smaller caps. The web app limits budgets to 5,000 evaluations, at most five seeds, 40 TSP cities, 100 items, or 12 jobs. CLI/custom instances support the model limits. Exact references have their own complexity caps.

TSPLIB import supports only `TYPE: TSP` with `EDGE_WEIGHT_TYPE: EUC_2D` and IDs 1..DIMENSION. It sorts coordinates by ID, uses `floor(distance + 0.5)`, and rejects unsupported GEO, ATT, ATSP and explicit-matrix formats. The distributed `.tsp` is synthetic; no third-party benchmark data is redistributed.

## Repository map

| File | Responsibility |
| --- | --- |
| `combinatorial_opt/problems.py` | Feasibility contracts, objective functions, job-shop decoder, synthetic instances |
| `core.py` | Budget accounting, incumbents, result schema, generic annealing |
| `tsp.py`, `knapsack.py`, `scheduling.py` | Implementations of the algorithms |
| `experiment.py` | References, labeled gaps, multiple seeds, summaries and provenance |
| `io.py` | JSON/TSPLIB input and JSON/CSV output |
| `report.py`, `web/index.html` | Offline dashboard and visualizations |
| `server.py`, `__main__.py` | Local computation endpoint and CLI |
| `tests/` | Exhaustive small-instance checks, invariants, reproducibility, API and export tests |
| `tools/` | Notebook generation/validation, benchmark reproduction, optional browser checks |
| `benchmarks/` | Measured runs, size sweep, validation evidence |

## Verify and reproduce

```bash
python -m pytest -q
python tools/validate_notebook.py
python tools/run_benchmarks.py
```

The recorded benchmark has three instance seeds per problem, five solver seeds per stochastic method, and a 2,000-evaluation cap. `benchmarks/scaling.json` separately varies TSP size at a fixed 1,000-evaluation budget. Exact references are outside those budgets. All demo coordinates/items/jobs are synthetic; measured quality and runtime are not general performance promises.

The notebook validator executes every code cell in fresh IPython processes in both project and standalone directories, validates the notebook schema and exported dashboard data, and optionally writes outputs with `--write-outputs`. It does not test Jupyter server/kernel transport. `tools/build_notebook.py` regenerates the notebook from source and resets outputs; follow it with the validator when changing algorithms.

Optional browser checks:

```bash
python -m pip install -e ".[browser]"
python -m playwright install chromium
python tools/validate_browser.py
```

These exercise both static and live modes, all three problem views, algorithm/seed selection, JSON downloads, real new computations, error handling, text escaping and a 390px mobile layout. CI is supplied for tests and notebook execution; it has not run on your GitHub account yet.

## Limits and extensions

This release implements three problem families thoroughly enough to learn from and compare. It does not implement CVRP, graph coloring, branch-and-bound, 3-opt, ALNS or an OR-Tools adapter. Those are natural extensions of the broader laboratory proposal.

The job-shop decoder appends work to each machine; it does not fill earlier gaps. SPT is a priority rule over each job's next operation, not a real-time event scheduler. Repair-based knapsack search is biased by the repair rule. The TSP GA uses order crossover and elitism, ACO is a basic Ant System, and tabu uses sampled swaps. These are readable reference implementations, not tuned state-of-the-art solvers.

A useful next step is an optional OR-Tools comparison with explicit `OPTIMAL`/`FEASIBLE` status handling, followed by larger public datasets and wall-clock-budget experiments. Add those deliberately rather than interpreting the current tiny synthetic benchmark as production evidence.

## References

- [OR-Tools traveling salesperson guide](https://developers.google.com/optimization/routing/tsp) — independent routing models and solver usage.
- [OR-Tools job-shop guide](https://developers.google.com/optimization/scheduling/job_shop) — precedence, exclusivity and makespan modeling.
- [Gerhard Reinelt, TSPLIB95 format specification](https://www.or.uni-bonn.de/lectures/ws17/co_exercises/programming/tsp/tsp95.pdf) — interchange conventions, including EUC_2D distance rounding.

MIT licensed. These implementations and synthetic examples are provided for learning and experimentation.
