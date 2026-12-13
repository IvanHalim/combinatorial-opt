"""Precedence-preserving job permutations, dispatch rules and annealing."""
import time
from .core import Search, anneal


def schedule_objective(problem, decoder):
    if decoder == "append":
        return problem.evaluate
    if decoder == "insertion":
        return lambda order: problem.evaluate(order, decoder)
    raise ValueError("decoder must be append or insertion")


def dispatch_order(problem, rule="shortest_processing_time"):
    next_op = [0]*len(problem.jobs)
    order = []
    for _ in problem.tokens:
        available = [j for j, job in enumerate(problem.jobs) if next_op[j] < len(job)]
        if rule == "shortest_processing_time":
            j = min(available, key=lambda j: (problem.jobs[j][next_op[j]][1], j))
        elif rule == "job_order":
            j = min(available)
        else:
            raise ValueError("unknown dispatch rule")
        order.append(j)
        next_op[j] += 1
    return order


def shortest_processing_time(problem, budget=2000, seed=0, decoder="append"):
    search = Search(problem, "shortest_processing_time", budget, seed, dict(decoder=decoder),
                    objective=schedule_objective(problem, decoder))
    search.evaluate(dispatch_order(problem))
    return search.finish("constructed")


def job_order(problem, budget=2000, seed=0, decoder="append"):
    search = Search(problem, "job_order", budget, seed, dict(decoder=decoder), objective=schedule_objective(problem, decoder))
    search.evaluate(dispatch_order(problem, "job_order"))
    return search.finish("constructed")


def random_search(problem, budget=2000, seed=0, decoder="append"):
    search = Search(problem, "random_search", budget, seed, dict(decoder=decoder), objective=schedule_objective(problem, decoder))
    while search.remaining:
        order = problem.tokens
        search.rng.shuffle(order)
        search.evaluate(order)
    return search.finish()


def swap_tokens(current, rng):
    candidate = current.copy()
    if len(candidate) > 1:
        i, j = rng.sample(range(len(candidate)), 2)
        candidate[i], candidate[j] = candidate[j], candidate[i]
    return candidate


def critical_moves(schedule):
    """Trace one tight predecessor chain; prefer machine arcs when two arcs tie."""
    ordered = sorted(schedule, key=lambda op: (op["start"], op["job"], op["operation"]))
    previous_machine, previous_job = {}, {}
    machine_pred, job_pred = [], []
    for i, op in enumerate(ordered):
        machine_pred.append(previous_machine.get(op["machine"]))
        job_pred.append(previous_job.get(op["job"]))
        previous_machine[op["machine"]] = previous_job[op["job"]] = i
    moves = []
    i = max(range(len(ordered)), key=lambda k: ordered[k]["end"])
    while True:
        m, j = machine_pred[i], job_pred[i]
        if m is not None and ordered[m]["end"] == ordered[i]["start"]:
            # Promote this occurrence immediately before m without crossing its own job predecessor.
            if ordered[m]["job"] != ordered[i]["job"] and (j is None or j < m):
                moves.append((m, i))
            i = m
        elif j is not None and ordered[j]["end"] == ordered[i]["start"]:
            i = j
        else:
            break
    return [op["job"] for op in ordered], moves


def simulated_annealing(problem, budget=2000, seed=0, temperature=None, cooling_end=0.001,
                        decoder="append", neighborhood="swap", acceptance="metropolis", cooling="geometric"):
    started = time.perf_counter()
    if neighborhood not in ("swap", "critical"):
        raise ValueError("neighborhood must be swap or critical")
    diagnostics = dict(guidance_decodes=0, critical_moves=0)
    def neighbor(current, rng):
        if neighborhood == "critical" and rng.random() < 0.75:
            order, moves = critical_moves(problem.decode(current, decoder))
            diagnostics["guidance_decodes"] += 1
            if moves:
                before, take = rng.choice(moves)
                order.insert(before, order.pop(take))
                diagnostics["critical_moves"] += 1
                return order
        return swap_tokens(current, rng)
    temperature = max(1.0, problem.lower_bound()*0.25) if temperature is None else temperature
    result = anneal(problem, dispatch_order(problem), neighbor, budget, seed, temperature, cooling_end,
                    parameters=dict(decoder=decoder, neighborhood=neighborhood), acceptance=acceptance,
                    cooling=cooling, started=started, objective=schedule_objective(problem, decoder))
    result.diagnostics.update(diagnostics)
    return result


ALGORITHMS = dict(job_order=job_order, shortest_processing_time=shortest_processing_time,
                  random_search=random_search, simulated_annealing=simulated_annealing)
