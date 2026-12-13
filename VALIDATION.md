# Validation record

Measured on 6 December 2026 with Python 3.12.16 on macOS 13.4, arm64. The report contains the commands, seed design, resource measurements and limitations. [Improvement report](IMPROVEMENT_REPORT.md)

| Check | Observed outcome |
| --- | --- |
| Baseline checkout at `6d739a4` | 100 tests passed. Both fresh notebook modes executed 43 code cells. All 150 original and 20 scaling runs reproduced their instance, solution, objective and incumbent history. |
| Updated full suite | 155 passed with OR-Tools installed. In a separate interpreter without OR-Tools, 151 passed and the four optional integration cases skipped. |
| Exact algorithms | Held–Karp and knapsack DP match independent enumeration. Every sequence on three tiny job shops was decoded both ways. Each decoder's best makespan and CP-SAT's optimum match an independent machine-order enumeration with cycle detection and longest paths. |
| Search accounting | Full and screened 2-opt agree on solutions, stop reasons and histories. Tests cover wraparound, the entire tour, duplicates, half-up rounding, typed budgets, subnormal temperatures, acceptance, selection, pheromone, tabu aspiration, repair and setup timing. |
| Independent scheduling reference | FT06 optimum and bound both 55. A timed 12 × 8 run supplied a feasible incumbent of 151 and lower bound 130. A short-limit FT06 solve returned UNKNOWN, no incumbent, and an analytical reference bound of 47. |
| Notebook | 49 code cells and 25 explanation cells. All four runs passed across project/standalone and IPython/real ipykernel. Four SVGs in saved outputs, 180 package/inline run comparisons, verified JSON round-trip and zero observed socket connects in the two in-process executions. |
| Benchmark evidence | Replayed the anchors, scaling sweep, 49-case fast design and 97-case long design. Checked every stored heuristic solution, first-hit event, budget and history. All 2,735 long-study runs reproduced their untimed records. |
| Browser | Headless installed Chrome passed static, local and distributed-HTML checks, including computed variants, saved-case switching, FT06, downloads and the 390-pixel viewport. Zero observed page errors or external HTTP requests. |
| Packaging | Built the source distribution, built a wheel from it, installed the wheel without dependencies in a new environment, and exercised its CLI, bundled data/template and loopback API from outside the source tree. |

The standalone interpreter was checked for package absence before execution. The project environment had an editable installation. Timing depends on hardware and concurrent activity. Windows, Linux and hosted CI were outside this local validation run.

[Baseline measurements](benchmarks/baseline.json) · [Full tests](benchmarks/test_validation.json) · [Notebook](benchmarks/notebook_validation.json) · [Browser](benchmarks/browser_validation.json) · [Wheel](benchmarks/package_validation.json) · [CP-SAT statuses](benchmarks/reference_checks.json)
