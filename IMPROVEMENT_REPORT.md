# Improvement report

**6 December 2026 · baseline `6d739a4` · laboratory v0.2.0**

The historical runs reproduce. The new experiments show where the choice of representation matters. Holding dispatch priorities fixed on FT06, earliest-gap insertion reduced makespan from 109 to 83 in one evaluation. In knapsack, exchanging feasible items improved short-run quality on tightly constrained, correlated instances. Density repair reached more optima in the longer study. The original methods remain available with their original defaults.

## Baseline and defects

The working tree started clean on `main`. I inspected the README, validation record, workflow, models, solver implementations, tests, generators, notebook, server, viewer and recorded bundles. The checkout contained no additional repository instruction file. I ran the baseline in an export of the original commit.

- **100 tests passed in 4.78 s.** The original notebook executed all 43 code cells in fresh project and standalone IPython processes. Each produced two SVGs.
- The original nine cases reproduced all 150 search records. The four-size sweep reproduced another 20. Instance identities, objectives, reconstructed solutions, histories, evaluation counts and stop reasons matched. Density greedy alone solved two of three original knapsacks. On one 12-city case nearest neighbor already attained the exact optimum. Random dispatch sequences reached the certified load on two of the three original scheduling instances.
- A valid positive subnormal initial temperature could cool to zero and raise `ZeroDivisionError` on a worsening move. A zero effective temperature now rejects worsening moves. Tests also exercise both endpoint temperatures and the different intermediate acceptance decisions under linear and geometric cooling.
- The TSPLIB importer could discard a fixed-edge section placed before the coordinates and solve a different, unconstrained TSP. It now rejects unsupported sections, ambiguous headers and incompatible formats. Half-up edge rounding and sorting by node ID are preserved.
- Annealing initialized the route, selection or dispatch order before starting its timer. Timing now includes construction and the initial score. A clock-controlled test checks the first-hit timestamp. The former notebook validator emitted a constant zero for network calls. The IPython validator now observes socket connection events.
- The old dashboard treated every non-optimal reference as a bound and described custom imports as synthetic. The viewer now distinguishes a feasible witness, an optimum and a bound, and uses recorded provenance. Old result bundles remain readable. [Baseline measurements](benchmarks/baseline.json)

## Algorithm contracts

| Component | Implementation and independent checks |
| --- | --- |
| Exact TSP and knapsack | Held–Karp minimizes path cost over the predecessor and closes the cycle. Parent pointers reconstruct the tour. Knapsack reads only the previous DP row and backtracks changes in value. Small independent permutation/subset enumeration checks the objective of each reconstructed solution. Limits remain 16 cities and two million item/capacity cells. |
| TSP neighborhoods | The start city fixes rotation. Adjacent tail transpositions make the reversal neighborhood connected. First-improvement 2-opt restarts after acceptance and reports a local optimum only after exhausting its scan. The reference scorer is still available. |
| Annealing | Delta is signed relative to the current state in the problem's objective sense. Ties and improvements are accepted. Metropolis can accept a loss, descent cannot. For at least two proposals the first and last temperatures are the declared endpoints. A single proposal uses the initial temperature. Each proposal consumes one score, including a repeated parent. |
| GA, ants and tabu | GA uses tournaments of up to three, one cached elite, left-to-right order fill around a fixed segment, and reversal mutation. Its crossover is a deliberate order-preserving variant. Ant System samples log-scaled weights, evaporates once per batch, and deposits inverse tour length symmetrically, including the closing edge. Tabu memory is keyed by swapped cities, permits a strict new incumbent through aspiration and clears after a wholly forbidden sample. Tests isolate these choices, including pheromone weights on the next ant and a forbidden pair that creates a new best tour. |
| Knapsack | Repaired one/two-bit proposals retain the original density projection. The drop order is computed once per search. Random removal changes only the projection. Feasible moves choose add, remove or exchange, then a feasible item. Unavailable move types hold position and still count. Adds and removes connect feasible subsets through the empty set. A small exact move graph checks reachability. |
| Job shop | The kth job token releases that job's kth operation. Append uses machine completion times. Insertion scans booked intervals from job readiness for the first gap that fits. Critical guidance traces one tight predecessor chain, promotes an eligible competing operation and preserves within-job order. A 25% uniform-swap branch preserves reachability. The move acts on one eligible pair drawn from that chain. |
| Independent scheduling model | A separate CP-SAT interval model enforces precedence and machine exclusivity. A verifier checks IDs, completeness, durations, precedence and exclusivity without calling either decoder. On three tiny models, including a repeated machine, all priority sequences passed both decoders. Their best makespans matched independent enumeration of machine orders with cycle rejection and DAG longest paths. Each exported schedule is revalidated. |

The optional reference adapter preserves status, incumbent, raw lower bound, time limit and solver time separately. In measured CLI runs, FT06 gave OPTIMAL with incumbent/bound 55/55. A 12 × 8 case gave FEASIBLE with 151/130 at 20 ms. FT06 at one nanosecond gave UNKNOWN, no incumbent and raw solver bound zero. Its analytical bound of 47 remained valid. INFEASIBLE and MODEL_INVALID surface as errors for this serially feasible model. [Observed statuses](benchmarks/reference_checks.json) · [CP-SAT documentation](https://developers.google.com/optimization/cp/cp_solver)

## Experimental design

The fast design uses three independent instance seeds per synthetic cell and three solver seeds per stochastic method. The long design uses six and five. Deterministic methods run once per instance. A cell fixes family, size, structure and, where applicable, capacity fraction or machine count. Comparing capacities at the same seed deliberately reuses the item set. Changing the bottleneck multiplier at the same seed keeps machine routes paired. The independent unit for a paired comparison is an instance draw within its cell.

Fast TSP uses 14 and 44 cities with uniform or three-cluster geometry. Knapsack uses 28 and 64 items, independent or correlated values, and capacity fractions 0.18 and 0.50. Job shops use 5 × 4 and 9 × 6 layouts with balanced durations or a fourfold slowdown on machine 0. The long configuration increases size and search effort. FT06 adds the same public instance to both designs. The licensed matrices, exact transformation, upstream digest, independent reference schedule and acquisition script ship with the project. [Configurations](configs) · [FT06 source and license](examples/public/README.md)

The comparisons change initialization, acceptance, cooling, GA population, bit-flip repair, feasible neighborhood, decoder and critical guidance. The feasible-versus-repaired comparison changes the proposal mechanism and the need for repair together. The separate random-versus-density comparison isolates the repair rule. The pilot used seeds 31 and 37. Notebook tuning freezes a temperature before evaluating instances 29 and 41. The recorded suites use instance seeds starting at 101 and predeclared settings. Larger TSP reference searches use solver seeds 901–903 outside the comparison budget. [Parameter pairs](combinatorial_opt/comparisons.json)

One candidate score includes initialization or one scored proposal. Search counters distinguish full objective calls, four-edge screens, DP transitions and auxiliary guidance decodes. First-hit times include setup. Misses have null first-hit fields and retain elapsed time, actual work and stop reason. Histories record incumbent changes plus the final charged score. Clock fields are excluded from deterministic replay. Raw objectives stay within their own family and metric.

## Findings

### Knapsack

Of 1,000 fixed-parent proposals at each pilot seed, 546 and 589 were overweight. Density repair mapped 304 and 332 proposals straight back to the greedy parent. This motivated both a repair-only control and a neighborhood that can explicitly replace a packed item. In the fast evaluation random removal reduced self-proposals from 11,661 to 812 out of 35,928. Its solutions were worse on average. Feasible moves had 15,997 holds, including unavailable additions or exchanges, yet improved the average gap.

| Fast method | Exact hits / runs | Misses | Mean gap to DP | Median run time |
| --- | ---: | ---: | ---: | ---: |
| Density greedy | 4 / 24 | 20 | 2.707% | 0.033 ms |
| Annealing, density repair | 20 / 72 | 52 | 0.722% | 6.26 ms |
| Annealing, random repair | 15 / 72 | 57 | 1.344% | 7.43 ms |
| Annealing, feasible moves | 22 / 72 | 50 | 0.450% | 5.59 ms |

These means weight the 24 instances equally after averaging their solver seeds. Each of the eight size/structure/capacity combinations contributes three instances. On tight correlated 28-item cases, feasible moves improved the seed-mean gap on all three independent instances, with median gain 1.17 percentage points. On half-capacity uncorrelated 64-item cases they lost on all three, by a median 0.06 points. For feasible moves, median time among hits was 0.039 ms at score one. The greedy start already solved four cases on all three seeds, which explains that short conditional time.

In the longer design density repair hit 103/240 optima, feasible-move annealing 63/240 and feasible-move descent 94/240. The larger sizes, added seeds and higher cap change together here. This comparison supports retaining both methods and the original default. [Fast paired results](benchmarks/study/paired.csv) · [Long paired results](benchmarks/long/paired.csv)

### Scheduling

For the 12 generated fast instances, the target was makespan at most 110% of the load lower bound. Append annealing reached it in 18/36 runs. Insertion with uniform swaps and insertion with critical guidance each reached it in 22/36, leaving 14 misses each. Median runtimes were 9.55, 14.19 and 28.93 ms, respectively. On the three balanced 9 × 6 instances, changing only the decoder improved every seed-mean bound gap, by a median 4.44 percentage points. On the three small bottleneck instances the same change tied every time.

| FT06, 500 scores | Mean makespan ± sample SD | Hits at 55 | Misses |
| --- | ---: | ---: | ---: |
| Random sequences, append | 60.33 ± 0.58 | 0 / 3 | 3 |
| Annealing, append + swaps | 59.00 ± 1.00 | 0 / 3 | 3 |
| Annealing, insertion + swaps | 57.00 ± 2.00 | 1 / 3 | 2 |
| Annealing, insertion + critical guidance | 55.67 ± 1.15 | 2 / 3 | 1 |

At 4,000 scores on the same FT06 instance, append annealing reached 55 in 4/5 runs and both insertion variants in 5/5. On the 24 generated long cases, insertion with swaps hit its target 86/120 times and critical guidance 84/120. The extra guidance decodes matter under a time constraint. Only the TSP timing experiment below actually fixes wall time. [Fast run records](benchmarks/study/runs.csv) · [Full long trajectories](benchmarks/long/results.json.gz)

### TSP and practical efficiency

On uniform 14-city cases, mean optimum gaps were 3.65% for nearest neighbor and 0.028% for full 2-opt. Changing Metropolis to descent lowered the seed-mean gap from 0.590% to 0.057%. On clustered cases at the same size, Metropolis averaged 0.687% and descent 0.997%. On the 44-city uniform cases a random start gave a 65.72% mean gap to the independent feasible witness, versus 10.14% from the nearest-neighbor start. One 44-city clustered descent run beat its witness by 1.12%. Only the 14-city figures here are measured optimality gaps.

Before optimization, cProfile on a 70-city, 6,000-score 2-opt run attributed 0.117 of 0.130 profiled seconds to full tour evaluation. The corresponding knapsack pilot spent 0.132 of 0.353 s in repair, and scheduling spent 0.215 of 0.283 s in decoding. Profiling motivated the symmetric four-edge screen and caching the density order. In screened 2-opt the full scorer still confirms promising moves and resolves close floating-point comparisons. It never accumulates a chain of estimated incumbent costs.

At 96 cities and 6,000 candidate scores, both 2-opt implementations returned identical tours and entire incumbent histories on all three instances. Each screened run used 5,999 edge checks and 20–24 full calls including initialization. Across five alternating-order timing repeats per instance, full and screened medians were 61.75 and 2.26 ms. The median paired ratio was **27.29×** (range 25.39–28.41×). This measures the implementations on the validation host. The 15 timing pairs represent three independent instances.

A separate 12 ms soft deadline, checked between candidates after initialization, gave median work of 1,120–1,128 scores per instance for full scoring and 35,233–36,035 for screened scoring. All 30 timed runs stopped at the deadline. Actual elapsed time was 12.000–12.011 ms. Median distance on seed 101 was 912.77 versus 847.20. The other two seeds also favored screened scoring. [Raw trials and pilot](benchmarks/efficiency.json)

### Compute cost

| Recorded serial run | Instances / search runs | Candidate scores | Solver elapsed sum | End-to-end | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fast | 49 / 867 | 392,161 | 6.28 s | 7.69 s | 66.0 MiB |
| Long | 97 / 2,735 | 10,260,761 | 212.11 s | 218.22 s | 92.4 MiB |

End-to-end measurements include references, export and run verification performed by the study. Peak memory includes retained run histories. Wall times varied across replays and with other local activity. Full long-run evidence is compressed in the ZIP. [Fast manifest](benchmarks/study/manifest.json) · [Long manifest](benchmarks/long/manifest.json)

## Validation commands and outcomes

Local execution used macOS 13.4 arm64 and Python 3.12.16. The project venv had pytest 9.2.0, OR-Tools 9.15.6755, Playwright 1.65.3 and build 1.6.1. In the commands below, run from the repository root. These shell variables identify the actual interpreters and baseline location used.

```sh
PY=.venv/bin/python
STAND=/Users/ivan/Documents/GitHub/stochastic-opt/.venv/bin/python
BASE=/private/tmp/combinatorial-baseline.yMT7LW
export MPLCONFIGDIR=/private/tmp/co-mpl IPYTHONDIR=/private/tmp/co-ipython
export JUPYTER_RUNTIME_DIR=/private/tmp/co-jupyter
```

**Baseline.** The sandbox initially blocked binding the HTTP fixture. The other 91 tests passed in that environment. The complete suite passed with local socket access.

```sh
git archive 6d739a4 | tar -x -C "$BASE"
(cd "$BASE" && "$STAND" -m pytest -q)
(cd "$BASE" && "$STAND" tools/validate_notebook.py)
(cd "$BASE" && "$STAND" tools/run_benchmarks.py)
git show 6d739a4:benchmarks/results.json > outputs/original-results.json
git show 6d739a4:benchmarks/scaling.json > outputs/original-scaling.json
"$PY" tools/verify_replay.py --legacy outputs/original-results.json "$BASE/benchmarks/results.json"
"$PY" tools/verify_replay.py --legacy outputs/original-scaling.json "$BASE/benchmarks/scaling.json"
"$PY" tools/verify_replay.py --legacy "$BASE/benchmarks/results.json" benchmarks/results.json
"$PY" tools/verify_replay.py --legacy "$BASE/benchmarks/scaling.json" benchmarks/scaling.json
```

The baseline profile used the following workload, one cProfile run per family. Times in the profile table are instrumented cumulative times.

```python
import cProfile, pstats
from combinatorial_opt import tsp, knapsack, scheduling
from combinatorial_opt.problems import demo_problem

for kind, size, solve in [("tsp", 70, tsp.two_opt), ("knapsack", 80, knapsack.simulated_annealing),
                          ("jobshop", 10, scheduling.simulated_annealing)]:
    profile = cProfile.Profile()
    result = profile.runcall(solve, demo_problem(kind, size, 31), 6000, 3)
    pstats.Stats(profile).strip_dirs().sort_stats("cumulative").print_stats(8)
```

**Tests and notebook.** The full suite passed all 155 tests. Without OR-Tools, 151 passed and four optional integrations skipped. The generated notebook matched its source. Each of the four execution modes completed all 49 code cells. Both project runs compared 180 inline/package records across all three families, budgets 1 and 41, multiple instances, seeds and controlled variants. The standalone worker and kernel checked package absence in a clean temporary working directory. Four SVGs and the downloadable viewer were verified. Real kernel transport required loopback access.

```sh
"$PY" -m pytest -q --junitxml=outputs/pytest.xml
"$STAND" -m pytest -q --junitxml=outputs/pytest-core.xml
"$PY" tools/build_notebook.py
"$PY" tools/build_notebook.py --check
"$PY" tools/validate_notebook.py --kernel --standalone-python "$STAND" --write-outputs
```

**Public data and independent references.** The pinned download passed the source digest check and rebuilt the distributed JSON byte for byte. Documented CP-SAT CLI runs produced OPTIMAL, FEASIBLE and UNKNOWN as described above. A tight wall limit may return a different incumbent or status on another machine.

```sh
curl --fail --location --silent --show-error https://raw.githubusercontent.com/google/or-tools/v9.12/examples/python/jobshop_ft06_distance_sat.py -o /private/tmp/co-ft06.py
"$PY" tools/acquire_ft06.py --source /private/tmp/co-ft06.py --out /private/tmp/co-rebuilt-ft06.json
cmp examples/public/ft06.json /private/tmp/co-rebuilt-ft06.json
"$PY" -m combinatorial_opt benchmark --instance examples/public/ft06.json --algorithms job_order --target 55 --seeds 0 --budget 1 --cp-sat-seconds 5 --out outputs/cp-optimal
"$PY" -m combinatorial_opt benchmark --problem jobshop --size 12 --structure balanced --machines 8 --instance-seeds 101 --seeds 0 --budget 1 --algorithms job_order --cp-sat-seconds .02 --out outputs/cp-feasible
"$PY" -m combinatorial_opt benchmark --instance examples/public/ft06.json --algorithms job_order --seeds 0 --budget 1 --cp-sat-seconds 1e-9 --out outputs/cp-unknown
```

**Replays.** The original 150 runs, 20 scaling runs, all 867 fast-study runs and all 2,735 long-study runs matched on untimed data. The replay validator also reconstructs and checks each solution, reference gap, evaluation count, history and first-hit event. Time fields are validated against their own run. The long comparison used a saved copy of the first compact execution and a fresh compact generation.

```sh
"$PY" tools/run_study.py --config configs/fast.json --out benchmarks/study
"$PY" tools/run_study.py --config configs/fast.json --out outputs/replay/study
"$PY" tools/run_benchmarks.py
"$PY" tools/run_benchmarks.py --out outputs/replay/anchors --dashboard outputs/replay/dashboard.html
"$PY" tools/verify_replay.py benchmarks/results.json outputs/replay/anchors/results.json
"$PY" tools/verify_replay.py benchmarks/scaling.json outputs/replay/anchors/scaling.json
"$PY" tools/verify_replay.py benchmarks/study/results.json outputs/replay/study/results.json
"$PY" tools/run_study.py --config configs/long.json --out benchmarks/long --compact
mkdir -p outputs/replay/long
cp benchmarks/long/results.json.gz outputs/replay/long/results.json.gz
"$PY" tools/run_study.py --config configs/long.json --out benchmarks/long --compact
"$PY" tools/verify_replay.py benchmarks/long/results.json.gz outputs/replay/long/results.json.gz
"$PY" tools/profile_search.py
```

**Distribution, CLI and browser.** The wheel validator builds an sdist and then a wheel from that sdist. It installs only the wheel in a fresh venv and imports from site-packages outside the checkout. It exercises the console entry point for demo, custom TSPLIB, structured parameterized runs, public scheduling input, reporting and serving saved results. It checks CSV row counts and sends real GET and POST requests. The browser validator uses the installed Chrome executable configured in the named JSON file. Static and live modes, seed switching, the signed-gap and censored-hit displays, the FT06 Gantt chart, downloads, successful requests, rejected requests, escaped labels and the 390px viewport passed. The original v0.1 bundle also rendered with its missing target fields marked unrecorded. There were zero observed JavaScript errors or external HTTP requests.

```sh
"$PY" tools/validate_package.py
"$PY" tools/validate_browser.py --browser-config /private/tmp/co-chrome.json --legacy-results outputs/original-results.json
"$PY" -m combinatorial_opt report benchmarks/long/results.json.gz --out outputs/long.html
"$PY" tools/package_project.py --verify-extracted
```

The source ZIP uses an explicit distribution file list, one project directory and a CRC integrity check. Extraction was tested with site packages disabled. The extracted CLI generated a new three-case demo, rendered the compressed long study, checked notebook synchronization and independently verified all four result bundles. It includes the full notebook, offline HTML, tests and measured study data. Local environments, Git internals, caches and scratch output directories are outside its file list. [Machine-readable validation records](benchmarks)

## Remaining limits and next experiments

- Each fast synthetic cell has three independent instance seeds. One public scheduling instance cannot establish external validity. More independently licensed scheduling and packing instances would test how the findings transfer. TSPLIB support is deliberately limited to symmetric EUC_2D input.
- The long design changes both budget and instance size. A matched multi-budget study on the same instances would explain the knapsack reversal more precisely. For scheduling, matched soft deadlines would test whether critical guidance repays its extra decoding cost.
- The larger TSP reference pool uses annealing, so comparisons with that witness depend on its construction. Both the feasible tour and the weaker MST bound are retained. Stronger certified lower bounds would narrow this uncertainty.
- The local validation host covered Python 3.12 and Chrome on macOS. Hosted CI, other operating systems and interactive JupyterLab sessions were outside the executed checks. IPython and actual Jupyter kernel transport were exercised separately.
