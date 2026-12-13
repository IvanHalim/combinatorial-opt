"""0/1 knapsack: exact dynamic programming, a greedy trap, and repair."""
import time
from .core import Search, anneal, exact_result


def greedy_selection(problem):
    selection, remaining = [0]*len(problem.weights), problem.capacity
    order = sorted(range(len(selection)), key=lambda i: (-problem.values[i]/problem.weights[i], i))
    for i in order:
        if problem.weights[i] <= remaining:
            selection[i] = 1
            remaining -= problem.weights[i]
    return selection


def repair(problem, selected, *, drop_order=None, rng=None, diagnostics=None):
    """Drop selected items until feasible. A supplied RNG chooses a random drop order."""
    selected = list(selected)
    weight = sum(w*x for w, x in zip(problem.weights, selected))
    if weight > problem.capacity:
        if diagnostics is not None:
            diagnostics["overweight_proposals"] += 1
        if rng is not None:
            drop_order = [i for i, bit in enumerate(selected) if bit]
            rng.shuffle(drop_order)
        elif drop_order is None:
            drop_order = density_order(problem)
        for i in drop_order:
            if selected[i]:
                selected[i] = 0
                weight -= problem.weights[i]
                if diagnostics is not None:
                    diagnostics["items_dropped"] += 1
                if weight <= problem.capacity:
                    break
    return selected


def density_order(problem):
    return sorted(range(len(problem.weights)), key=lambda i: (problem.values[i]/problem.weights[i], i))


def feasible_move(problem, current, rng):
    """Choose add, remove or exchange with equal probability; an unavailable move holds."""
    selected = current.copy()
    inside = [i for i, bit in enumerate(current) if bit]
    slack = problem.capacity - sum(problem.weights[i] for i in inside)
    move = rng.choice(("add", "remove", "exchange"))
    if move != "add":
        if not inside:
            return selected
        drop = rng.choice(inside)
        selected[drop] = 0
        slack += problem.weights[drop]
        if move == "remove":
            return selected
    fits = [i for i, bit in enumerate(current) if not bit and problem.weights[i] <= slack]
    if not fits:
        return current.copy()
    selected[rng.choice(fits)] = 1
    return selected


def greedy(problem, budget=2000, seed=0):
    search = Search(problem, "greedy", budget, seed)
    search.evaluate(greedy_selection(problem))
    return search.finish("constructed")


def random_search(problem, budget=2000, seed=0):
    search = Search(problem, "random_search", budget, seed)
    order = density_order(problem)
    while search.remaining:
        search.evaluate(repair(problem, [search.rng.randrange(2) for _ in problem.weights], drop_order=order))
    return search.finish()


def simulated_annealing(problem, budget=2000, seed=0, temperature=None, cooling_end=0.001,
                        neighborhood="flips", repair_rule="density", acceptance="metropolis", cooling="geometric"):
    started = time.perf_counter()
    if neighborhood not in ("flips", "feasible") or repair_rule not in ("density", "random", "none"):
        raise ValueError("unknown knapsack neighborhood or repair rule")
    if (neighborhood == "feasible") != (repair_rule == "none"):
        raise ValueError("feasible moves require repair_rule='none'; flips require density or random repair")
    order = density_order(problem) if repair_rule == "density" else None
    diagnostics = dict(overweight_proposals=0, items_dropped=0, repaired_to_parent=0)
    def neighbor(current, rng):
        if neighborhood == "feasible":
            return feasible_move(problem, current, rng)
        selected = current.copy()
        # One- and two-bit moves permit swaps even when capacity is full.
        for i in rng.sample(range(len(selected)), min(len(selected), rng.choice([1, 2]))):
            selected[i] ^= 1
        candidate = repair(problem, selected, drop_order=order,
                           rng=rng if repair_rule == "random" else None, diagnostics=diagnostics)
        diagnostics["repaired_to_parent"] += candidate == current
        return candidate
    temperature = max(1.0, sum(problem.values)/len(problem.values)*0.4) if temperature is None else temperature
    result = anneal(problem, greedy_selection(problem), neighbor, budget, seed, temperature, cooling_end,
                    parameters=dict(neighborhood=neighborhood, repair_rule=repair_rule), acceptance=acceptance,
                    cooling=cooling, started=started)
    result.diagnostics.update(diagnostics)
    return result


def dynamic_programming(problem):
    started = time.perf_counter()
    n, capacity = len(problem.weights), min(problem.capacity, sum(problem.weights))
    if n*(capacity+1) > 2_000_000:
        raise ValueError("knapsack DP limited to 2 million item/capacity cells")
    rows = [[0]*(capacity+1)]
    for weight, value in zip(problem.weights, problem.values):
        previous = rows[-1]
        row = previous.copy()
        for c in range(weight, capacity+1):
            row[c] = max(previous[c], previous[c-weight]+value)
        rows.append(row)
    selected, c = [0]*n, capacity
    for i in range(n, 0, -1):
        if rows[i][c] != rows[i-1][c]:
            selected[i-1] = 1
            c -= problem.weights[i-1]
    return exact_result(problem, "dynamic_programming", selected, started, n*(capacity+1))


ALGORITHMS = dict(greedy=greedy, random_search=random_search, simulated_annealing=simulated_annealing)
