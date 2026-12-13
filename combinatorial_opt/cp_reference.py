"""Optional independent interval model for the classroom job shop."""
import math
import time
from .problems import validate_schedule


def solve_cp_sat(problem, seconds):
    if problem.kind != "jobshop" or not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("CP-SAT needs a job shop and a finite positive time limit")
    try:
        import ortools
        from ortools.sat.python import cp_model
    except ImportError as exc:
        raise ValueError("install combinatorial-opt[reference] to use CP-SAT") from exc

    started = time.perf_counter()
    model = cp_model.CpModel()
    horizon = sum(duration for job in problem.jobs for _, duration in job)
    tasks, machines, last_ends = {}, {}, []
    for j, job in enumerate(problem.jobs):
        for k, (machine, duration) in enumerate(job):
            start = model.new_int_var(0, horizon-duration, f"start_{j}_{k}")
            end = model.new_int_var(duration, horizon, f"end_{j}_{k}")
            interval = model.new_interval_var(start, duration, end, f"task_{j}_{k}")
            machines.setdefault(machine, []).append(interval)
            if k:
                model.add(start >= tasks[j, k-1][1])
            tasks[j, k] = start, end
        last_ends.append(end)
    for intervals in machines.values():
        model.add_no_overlap(intervals)
    span = model.new_int_var(int(problem.lower_bound()), horizon, "makespan")
    model.add_max_equality(span, last_ends)
    model.minimize(span)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    status = solver.solve(model)
    info = dict(status=solver.status_name(status), time_limit_seconds=seconds, workers=1, seed=0,
                version=ortools.__version__, solver_seconds=solver.wall_time, incumbent=None,
                schedule=None, best_bound=None)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        schedule = [dict(job=j, operation=k, machine=problem.jobs[j][k][0],
                         start=solver.value(start), end=solver.value(end))
                    for (j, k), (start, end) in tasks.items()]
        value = validate_schedule(problem, schedule)
        if value != solver.objective_value:
            raise RuntimeError("CP-SAT incumbent disagrees with independent schedule validation")
        info.update(incumbent=value, schedule=schedule)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE, cp_model.UNKNOWN):
        info["best_bound"] = solver.best_objective_bound
    info["elapsed_seconds"] = time.perf_counter()-started
    return info


def cp_reference(problem, info):
    status = info["status"]
    if status == "OPTIMAL":
        return dict(kind="optimum", label="CP-SAT proven makespan", value=info["incumbent"], solver=info)
    if status in ("FEASIBLE", "UNKNOWN"):
        bound = max(problem.lower_bound(), info["best_bound"])
        return dict(kind="lower_bound", label="Maximum of load and CP-SAT lower bounds", value=bound, solver=info)
    # Positive durations and the sum-of-durations horizon always admit a serial schedule.
    raise ValueError(f"CP-SAT returned {status} for a serially feasible job shop")
