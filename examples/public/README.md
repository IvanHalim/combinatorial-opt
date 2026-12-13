# Fisher–Thompson FT06

Six jobs each visit six machines. Minimize the largest completion time in integer time units. Jobs are ready at zero, operations are non-preemptive, machines have unit capacity and there are no setup times.

The machine routes and durations are the literal matrices in Google's Apache-2.0 example, copyright 2010–2025 Google LLC. The extractor pairs corresponding entries in their original order, preserves zero-based machine IDs and omits the example's extra job-distance constraints. Those constraints define a different scheduling problem. The distributed JSON is our conversion of the classic Fisher–Thompson instance. [Pinned upstream source](https://github.com/google/or-tools/blob/v9.12/examples/python/jobshop_ft06_distance_sat.py) · [Apache License 2.0](LICENSE-Apache-2.0.txt)

Run `python tools/acquire_ft06.py --out /tmp/ft06.json` and compare the result with `ft06.json`. The extractor checks the upstream SHA-256 before parsing Python literals. A local source copy works with `--source PATH`. All experiments use the distributed data offline.

The recorded reference in `ft06_reference.json` comes from an independent CP-SAT interval solve of the standard problem. It includes the instance fingerprint, feasible operation times, solver version, status, time limit and certified lower bound. Makespan and bound both equal 55. The study checks the witness and fingerprint on every load. Recompute with `python -m combinatorial_opt benchmark --instance examples/public/ft06.json --cp-sat-seconds 5 --algorithms job_order --seeds 0 --out outputs/ft06`. [Published FT06 metadata](https://job-shop-lib.readthedocs.io/en/stable/api/job_shop_lib.benchmarking.html) · [OR-Tools solver statuses](https://developers.google.com/optimization/cp/cp_solver)
