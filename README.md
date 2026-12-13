# Combinatorial optimization lab

Build a solver, verify its solution, then measure what changes when you alter one search decision. This lab covers symmetric traveling salesperson, 0/1 knapsack and non-preemptive job-shop scheduling. The models, exact DPs, search algorithms, experiment runner, CLI and local server use the Python standard library.

- **Learn by running the notebook.** Its 49 code cells contain the implementations inline, including reconstruction, move diagrams, machine timelines, worked exercises and the dashboard source. It runs independently of the installed package. [Step-by-step notebook](Build_Combinatorial_Opt_Step_by_Step.ipynb)
- **Explore the evidence offline.** Open the HTML file directly. It contains the 49 fast-study cases and nine original cases. Select a method and seed to inspect the solution, work counters, trajectory and target outcome. The paired table compares independent instances of the selected structure and size. [Interactive dashboard](Combinatorial_Opt_Demo.html)
- **Read the results.** On FT06, gap insertion reduced the makespan of fixed shortest-processing-time priorities from 109 to 83. The certified optimum is 55. More expensive critical guidance helped some short searches, and both insertion variants reached 55 on every longer run. [Improvement report](IMPROVEMENT_REPORT.md)

## Run locally

Use Python 3.10 or later. From the extracted project directory, create a virtual environment and activate it.

```sh
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1
python -m pip install -e .
python -m combinatorial_opt serve --results benchmarks/study/results.json
```

Open `http://127.0.0.1:8767`. The saved-case selector browses measurements already in memory. The **New experiment** form generates another instance and runs the original methods or controlled variants. Download the resulting JSON to keep it after reload. The loopback server accepts up to five seeds, 5,000 candidate scores per run, 40 cities, 100 items or 12 jobs. Choose another port with `--port`, and stop the server with Ctrl+C.

For the notebook, install the learning dependencies, open it, and select **Restart Kernel and Run All**. Each execution writes a new directory under `notebook_output/combinatorial_opt/`. Its optional server is off by default.

```sh
python -m pip install -e ".[learn,dev]"
python -m jupyterlab Build_Combinatorial_Opt_Step_by_Step.ipynb
```

## Models and solvers

| Problem | Reference | Search methods and assumptions |
| --- | --- | --- |
| Symmetric closed TSP | Held–Karp through 16 cities, MST lower bound above that | Nearest neighbor, independent tours, first-improvement 2-opt, reversal annealing, tournament GA with one elite, Ant System, sampled-swap tabu with aspiration. City 0 anchors rotations. Full and edge-screened 2-opt share a move order. |
| 0/1 knapsack | Integer-capacity DP through two million item/capacity cells, fractional upper bound above that | Density greedy, repaired random selections and annealing. Compare density and random removal under identical bit flips, or use feasible add/remove/exchange moves. All candidates scored are feasible. |
| Job shop | Maximum job/machine load lower bound, optional interval CP-SAT model, recorded FT06 certificate | Job-order and shortest-next-operation dispatch, random multiset permutations, swap annealing and critical-path guidance. Choose append or earliest-gap insertion. Every exported schedule is independently checked. |

JSON accepts 2–200 finite 2D TSP points, 1–500 positive-integer-weight knapsack items with nonnegative integer values and capacity, or 1–50 jobs with up to 20 ordered operations per job. Machine IDs are zero-based. There are no setups, release dates, preemptions or alternative machines. See the small instances for concrete inputs. [Examples](examples)

The TSPLIB reader supports symmetric `TYPE: TSP`, `EDGE_WEIGHT_TYPE: EUC_2D`, one coordinate section and node IDs 1 through DIMENSION. It sorts by ID and rounds **each edge** with `floor(distance + 0.5)` before summing the closed tour. Unsupported sections, fixed edges, explicit matrices, GEO, ATT and directed instances raise errors. The distributed square is synthetic. FT06 supplies a public scheduling benchmark with a checksum-verified acquisition script, license and reference witness. [FT06 provenance](examples/public/README.md)

## CLI and Python

```sh
python -m combinatorial_opt demo --budget 1000 --out outputs/demo
python -m combinatorial_opt benchmark --instance examples/synthetic_euc2d.tsp --budget 500 --out outputs/tsplib
python -m combinatorial_opt benchmark --problem tsp --structure clustered --size 44 --instance-seeds 101,203 --seeds 0,1,2 --algorithms two_opt --parameters '{"two_opt":{"scoring":"delta"}}' --out outputs/clustered
python -m combinatorial_opt benchmark --problem knapsack --structure correlated --capacity-fraction .18 --size 64 --budget 500 --out outputs/packing
python -m combinatorial_opt report outputs/packing/results.json --out outputs/packing.html
```

Each benchmark exports `results.json`, `runs.csv` and `dashboard.html`. The API avoids shell quoting and lets several configurations of the same method appear side by side.

```python
from combinatorial_opt.experiment import run_experiment
from combinatorial_opt.instances import structured_problem

p = structured_problem("jobshop", 9, 101, "balanced", machines=6)
case = run_experiment(p, budget=500, seeds=[0, 1, 2], variants={
    "append": ("simulated_annealing", {"decoder": "append"}),
    "insert": ("simulated_annealing", {"decoder": "insertion"}),
    "critical": ("simulated_annealing", {"decoder": "insertion", "neighborhood": "critical"}),
})
print(case["summary"])
```

To compute an independent scheduling reference, install the optional extra. CP-SAT uses one worker. The recorded FT06 study already runs offline without this dependency.

```sh
python -m pip install -e ".[reference]"
python -m combinatorial_opt benchmark --instance examples/public/ft06.json --cp-sat-seconds 5 --target 55 --out outputs/ft06
```

`OPTIMAL` supplies a proven optimum. With `FEASIBLE`, the reference stores the incumbent schedule separately from its certified lower bound. With `UNKNOWN`, the incumbent fields are null and the analytical load bound remains available. The reference records the time limit, actual solve time and solver version. [CP-SAT status definitions](https://developers.google.com/optimization/cp/cp_solver)

## Reproduce the experiments

```sh
python tools/run_study.py --config configs/fast.json --out outputs/fast
python tools/verify_replay.py benchmarks/study/results.json outputs/fast/results.json
python tools/run_benchmarks.py --out outputs/anchors --study outputs/fast/results.json --dashboard outputs/lab.html
python tools/run_study.py --config configs/long.json --out outputs/long --compact
python tools/verify_replay.py benchmarks/long/results.json.gz outputs/long/results.json.gz
python -m combinatorial_opt report benchmarks/long/results.json.gz --out outputs/long.html
python tools/profile_search.py --out outputs/efficiency.json
```

| Serial study | Cases / runs | Cap per run | Resources on the validation host |
| --- | ---: | ---: | --- |
| Fast | 49 / 867 | 500 | About 8 s, 66 MiB peak process memory |
| Long | 97 / 2,735 | 4,000 | About 4 min, under 100 MiB peak process memory |

A single CPU process is sufficient. Reserve 256 MiB of RAM and 15 MiB of output space for either study. The notebook, browser and CP-SAT have additional dependencies and resource needs. Configurations fix seeds, sizes, capacity fractions and reference effort. The method pairs live in a single file shared with the live app. [Fast configuration](configs/fast.json) · [Long configuration](configs/long.json) · [Controlled comparisons](combinatorial_opt/comparisons.json)

**Read each reference on its own terms.** Small TSP and knapsack cases have exact optima. Generated job shops use load bounds. Larger study tours use the best feasible witness from a separate three-seed search and also record the MST bound. A negative signed gap means a run beat that witness. For certified references a contradiction beyond floating-point tolerance raises an error. With a zero-valued reference, a nonzero percentage gap is undefined.

**Read the work counters together.** Initialization uses one candidate score. Scored tabu alternatives, repaired copies of a parent and infeasible move types that hold the current state all consume a score. Reusing an elite consumes no candidate score. `full_evaluations` counts complete objective calls. In screened 2-opt, `delta_checks` counts every four-edge comparison and promising moves receive full scoring too. These counters overlap. Guidance decodes, repair and construction consume time. References and export verification run separately.

**Read hits together with misses.** A run stops at its actual budget, construction, local optimum, lack of moves or a soft 2-opt deadline. First-hit score and elapsed time are null for misses. The fast study targets the exact optimum, the feasible witness, or 110% of a job-shop load bound. Summaries include all seeds in the success denominator. The paired CSV averages seeds within an instance before comparing variants across matched instances. Each family has its own objective and units.

## Check the project

```sh
python -m pytest -q
python tools/build_notebook.py --check
python tools/validate_notebook.py
python tools/validate_package.py
```

For real kernel transport, add `--kernel`. For a physically separate standalone environment, pass `--standalone-python PATH` pointing to an interpreter with IPython, matplotlib, nbformat, nbclient and ipykernel installed and the lab package absent. Regenerate after source changes with `python tools/build_notebook.py`, then save fresh outputs with `python tools/validate_notebook.py --write-outputs`.

For browser validation, install `".[browser]"` and run `python -m playwright install chromium`, followed by `python tools/validate_browser.py`. An installed Chrome executable can be supplied through a JSON file with an `executable_path` field and `--browser-config FILE`. The validator exercises the actual distributed HTML and the loopback app. Build the source ZIP with `python tools/package_project.py --verify-extracted`. [Validation record](VALIDATION.md)

## Repository map

| Path | Contents |
| --- | --- |
| `combinatorial_opt/problems.py`, `instances.py` | Models, decoders, independent schedule verifier and generators |
| `core.py`, `tsp.py`, `knapsack.py`, `scheduling.py` | Budgets, histories and readable search implementations |
| `cp_reference.py`, `experiment.py`, `io.py` | Independent reference model, target accounting and interchange |
| `combinatorial_opt/web/`, `server.py`, `__main__.py` | Offline viewer template, loopback service and CLI |
| `tools/`, `tests/`, `configs/` | Notebook generation, reproduction, regression tests and experiment designs |
| `benchmarks/` | Original and structured study runs, trajectories, paired comparisons, efficiency trials and validation records |

Project code and synthetic examples use the MIT license. The converted public FT06 data carries its upstream attribution and Apache 2.0 license. [Project license](LICENSE) · [Third-party notice](examples/public/README.md)
