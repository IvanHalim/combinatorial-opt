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


def repair(problem, selected):
    # Drop the lowest value/weight items until feasible; repair creates search bias.
    selected = list(selected)
    weight = sum(w*x for w, x in zip(problem.weights, selected))
    for i in sorted((i for i, x in enumerate(selected) if x), key=lambda i: (problem.values[i]/problem.weights[i], i)):
        if weight <= problem.capacity:
            break
        selected[i] = 0
        weight -= problem.weights[i]
    return selected


def greedy(problem, budget=2000, seed=0):
    search = Search(problem, "greedy", budget, seed)
    search.evaluate(greedy_selection(problem))
    return search.finish("constructed")


def random_search(problem, budget=2000, seed=0):
    search = Search(problem, "random_search", budget, seed)
    while search.remaining:
        search.evaluate(repair(problem, [search.rng.randrange(2) for _ in problem.weights]))
    return search.finish()


def simulated_annealing(problem, budget=2000, seed=0, temperature=None, cooling_end=0.001):
    def neighbor(current, rng):
        selected = current.copy()
        # One- and two-bit moves permit swaps even when capacity is full.
        for i in rng.sample(range(len(selected)), min(len(selected), rng.choice([1, 2]))):
            selected[i] ^= 1
        return repair(problem, selected)
    temperature = max(1.0, sum(problem.values)/len(problem.values)*0.4) if temperature is None else temperature
    return anneal(problem, greedy_selection(problem), neighbor, budget, seed, temperature, cooling_end)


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
