# Validation record — v0.1

Validated on 1 December 2026 in Python 3.12.14 on Linux. Machine-readable evidence is in `benchmarks/`.

| Check | Observed result |
| --- | --- |
| Test suite | 100 passed; zero failures/errors |
| Exact TSP | Held–Karp compared against independent enumeration on 2–8 cities across two seeds |
| Exact knapsack | DP compared against enumeration on six generated instances; greedy counterexample verified |
| Search contracts | Every method checked for feasibility, actual evaluation count, monotone incumbent history and reproducibility |
| Edge cases | Coincident cities, two-city tours, zero/unused capacity, one-operation jobs, repeated machines, malformed inputs |
| Job-shop constraints | Job precedence, machine exclusivity and duration checked across all sequences of a small instance; independent enumeration reaches makespan 11 |
| Notebook | All 43 code cells pass in project and standalone fresh IPython processes; 21 markdown cells and two saved SVG charts |
| Notebook outputs | Schema validation and embedded dashboard JSON round-trip pass; zero live network calls; default server flag false |
| Browser | Static and local modes pass; all problem views, algorithm/seed choices, download, computation and error handling exercised |
| Mobile and input rendering | 390px layout has no page overflow; hostile source label remains text; no JavaScript errors or external requests |
| Installable wheel | Imported in isolation, packaged HTML template found, three-case CLI demo and JSON/CSV/HTML exports succeed |
| Recorded experiments | 150 heuristic/search runs across nine instances at 2,000 evaluations; separate 8/12/20/40-city sweep at 1,000 evaluations |

The full test suite produced one environment warning from an unrelated preinstalled pytest plugin about a future pytest alias removal. No project test failed.

The notebook was executed through IPython; Jupyter server/kernel transport was not tested. A CI workflow for Python 3.10/3.12 on Windows/Linux is included but has not been run in the user's GitHub account. Windows execution was not tested locally. The optional browser validator requires Playwright and Chromium.

Exact references are outside heuristic budgets. Scheduling uses a lower bound rather than a proven optimum. These synthetic, small-instance timings are educational measurements, not production performance claims or a general ranking of algorithms.
