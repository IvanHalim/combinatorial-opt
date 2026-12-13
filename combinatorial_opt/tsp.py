"""Symmetric TSP: an exact anchor, constructive baseline and search methods."""
from itertools import combinations
import math
import time
from .core import Search, anneal, exact_result
from .problems import integer


def nearest_tour(problem):
    tour, unvisited = [0], set(range(1, len(problem.points)))
    while unvisited:
        nxt = min(unvisited, key=lambda j: (problem.distances[tour[-1]][j], j))
        tour.append(nxt)
        unvisited.remove(nxt)
    return tour


def reverse_segment(tour, rng):
    if len(tour) < 3:
        return list(tour)
    i, j = sorted(rng.sample(range(1, len(tour)), 2))
    return tour[:i] + list(reversed(tour[i:j+1])) + tour[j+1:]


def nearest_neighbor(problem, budget=2000, seed=0):
    search = Search(problem, "nearest_neighbor", budget, seed)
    search.evaluate(nearest_tour(problem))
    return search.finish("constructed")


def random_search(problem, budget=2000, seed=0):
    search = Search(problem, "random_search", budget, seed)
    while search.remaining:
        search.evaluate([0] + search.rng.sample(range(1, len(problem.points)), len(problem.points)-1))
    return search.finish()


def reversal_delta(distances, tour, i, j):
    """Cost change for an inclusive reversal in a symmetric closed tour."""
    if i == j or (i == 0 and j == len(tour)-1):
        return 0.0
    a, b, c, d = tour[i-1], tour[i], tour[j], tour[(j+1) % len(tour)]
    return (distances[a][c] + distances[b][d]) - (distances[a][b] + distances[c][d])


def two_opt(problem, budget=2000, seed=0, scoring="full", time_limit_seconds=None):
    search = Search(problem, "two_opt", budget, seed, dict(scoring=scoring, time_limit_seconds=time_limit_seconds))
    if scoring not in ("full", "delta"):
        raise ValueError("scoring must be full or delta")
    if time_limit_seconds is not None and (not math.isfinite(time_limit_seconds) or time_limit_seconds <= 0):
        raise ValueError("time_limit_seconds must be finite and positive")
    deadline = search.started + time_limit_seconds if time_limit_seconds is not None else None
    tour = nearest_tour(problem)
    value = search.evaluate(tour)
    while search.remaining:
        improved = False
        # Near floating-point ties, reproduce the full scorer's ordering.
        roundoff = 8 * len(tour) * math.ulp(max(value, 1.0))
        for i, j in combinations(range(1, len(tour)), 2):
            if not search.remaining:
                return search.finish()
            if deadline is not None and time.perf_counter() >= deadline:
                return search.finish("time_limit")
            if scoring == "delta":
                change = reversal_delta(problem.distances, tour, i, j)
                search.delta_checks += 1
                if change > roundoff or (problem.metric == "EUC_2D" and change >= 0):
                    search.evaluations += 1
                    continue
            candidate = tour[:i] + list(reversed(tour[i:j+1])) + tour[j+1:]
            new_value = search.evaluate(candidate)
            if new_value < value-1e-12:
                tour, value, improved = candidate, new_value, True
                break  # First improvement: restart the neighborhood scan.
        if not improved:
            return search.finish("local_optimum")
    return search.finish()


def simulated_annealing(problem, budget=2000, seed=0, temperature=None, cooling_end=0.001,
                        initialization="nearest", acceptance="metropolis", cooling="geometric"):
    # Scale temperature by distance, not by an arbitrary fixed unit.
    started = time.perf_counter()
    if initialization not in ("nearest", "random"):
        raise ValueError("initialization must be nearest or random")
    def initial(rng):
        if initialization == "nearest":
            return nearest_tour(problem)
        return [0] + rng.sample(range(1, len(problem.points)), len(problem.points)-1)
    temperature = max(1e-6, sum(map(sum, problem.distances))/(len(problem.points)**2)*0.3) if temperature is None else temperature
    return anneal(problem, initial, reverse_segment, budget, seed, temperature, cooling_end,
                  parameters=dict(initialization=initialization), acceptance=acceptance, cooling=cooling, started=started)


def order_crossover(a, b, rng):
    if len(a) < 3:
        return list(a)
    left, right = sorted(rng.sample(range(1, len(a)), 2))
    child = [None]*len(a)
    child[0] = 0
    child[left:right+1] = a[left:right+1]
    used = set(child)
    fill = iter(x for x in b[1:] if x not in used)
    for i in range(1, len(child)):
        if child[i] is None:
            child[i] = next(fill)
    return child


def genetic_algorithm(problem, budget=2000, seed=0, population=30, mutation_rate=0.25):
    integer(population, "population", 2, 1000)
    if not 0 <= mutation_rate <= 1:
        raise ValueError("mutation_rate must be in [0, 1]")
    search = Search(problem, "genetic_algorithm", budget, seed,
                    dict(population=population, mutation_rate=mutation_rate))
    first = nearest_tour(problem)
    pool = [(search.evaluate(first), first)]
    while len(pool) < population and search.remaining:
        tour = [0] + search.rng.sample(range(1, len(first)), len(first)-1)
        pool.append((search.evaluate(tour), tour))
    while search.remaining:
        # Elitism reuses a score; it does not secretly re-evaluate an individual.
        new_pool = [min(pool, key=lambda x: x[0])]
        def tournament():
            return min(search.rng.sample(pool, min(3, len(pool))), key=lambda x: x[0])[1]
        while len(new_pool) < population and search.remaining:
            child = order_crossover(tournament(), tournament(), search.rng)
            if search.rng.random() < mutation_rate:
                child = reverse_segment(child, search.rng)
            new_pool.append((search.evaluate(child), child))
        pool = new_pool
    return search.finish()


def ant_colony(problem, budget=2000, seed=0, ants=20, alpha=1.0, beta=3.0, evaporation=0.3):
    integer(ants, "ants", 1, 1000)
    if not all(math.isfinite(x) and 0 <= x <= 10 for x in (alpha, beta)):
        raise ValueError("alpha and beta must be finite and in [0, 10]")
    if not 0 < evaporation < 1:
        raise ValueError("evaporation must be in (0, 1)")
    search = Search(problem, "ant_colony", budget, seed,
                    dict(ants=ants, alpha=alpha, beta=beta, evaporation=evaporation))
    n = len(problem.points)
    pheromone = [[1.0]*n for _ in range(n)]
    search.evaluate(nearest_tour(problem))
    while search.remaining:
        colony = []
        for _ in range(min(ants, search.remaining)):
            tour, remaining = [0], set(range(1, n))
            while remaining:
                choices = sorted(remaining)
                i = tour[-1]
                log_weights = [alpha*math.log(pheromone[i][j])-beta*math.log(max(1e-9, problem.distances[i][j])) for j in choices]
                peak = max(log_weights)
                weights = [math.exp(w-peak) for w in log_weights]
                nxt = search.rng.choices(choices, weights=weights, k=1)[0]
                tour.append(nxt)
                remaining.remove(nxt)
            colony.append((search.evaluate(tour), tour))
        for i in range(n):
            for j in range(n):
                pheromone[i][j] = max(1e-12, pheromone[i][j]*(1-evaporation))
        for length, tour in colony:
            deposit = 1.0/max(length, 1e-9)
            for k in range(n):
                i, j = tour[k-1], tour[k]
                value = min(1e6, pheromone[i][j]+deposit)
                pheromone[i][j] = pheromone[j][i] = value
    return search.finish()


def tabu_search(problem, budget=2000, seed=0, tenure=7, candidates=24):
    integer(tenure, "tenure", 1, 10000)
    integer(candidates, "candidates", 1, 1000)
    search = Search(problem, "tabu_search", budget, seed, dict(tenure=tenure, candidates=candidates))
    current = nearest_tour(problem)
    search.evaluate(current)
    moves = list(combinations(range(1, len(current)), 2))
    if not moves:
        return search.finish("no_moves")
    forbidden, iteration = {}, 0
    while search.remaining:
        iteration += 1
        options = []
        for i, j in search.rng.sample(moves, min(candidates, len(moves), search.remaining)):
            candidate = current.copy()
            key = tuple(sorted((current[i], current[j])))
            candidate[i], candidate[j] = candidate[j], candidate[i]
            previous_best = search.best
            value = search.evaluate(candidate)
            if forbidden.get(key, 0) <= iteration or value < previous_best:
                options.append((value, candidate, key))
        if not options:
            # Release memory and sample again; evaluations already count.
            forbidden.clear()
            continue
        _, current, key = min(options, key=lambda x: x[0])
        forbidden[key] = iteration + tenure + 1
    return search.finish()


def held_karp(problem):
    n = len(problem.points)
    if n > 16:
        raise ValueError("Held–Karp is limited to 16 cities; exponential memory/time")
    started = time.perf_counter()
    dp, parent, transitions = {}, {}, 0
    for j in range(1, n):
        dp[(1 << j, j)] = problem.distances[0][j]
        parent[(1 << j, j)] = 0
    for size in range(2, n):
        for subset in combinations(range(1, n), size):
            mask = sum(1 << j for j in subset)
            for j in subset:
                previous = mask ^ (1 << j)
                options = [(dp[(previous, k)]+problem.distances[k][j], k) for k in subset if k != j]
                transitions += len(options)
                dp[(mask, j)], parent[(mask, j)] = min(options)
    mask = sum(1 << j for j in range(1, n))
    _, last = min((dp[(mask, j)]+problem.distances[j][0], j) for j in range(1, n))
    backwards = []
    while last:
        backwards.append(last)
        previous = parent[(mask, last)]
        mask ^= 1 << last
        last = previous
    return exact_result(problem, "held_karp", [0]+list(reversed(backwards)), started, transitions)


ALGORITHMS = dict(nearest_neighbor=nearest_neighbor, random_search=random_search,
                  two_opt=two_opt, simulated_annealing=simulated_annealing,
                  genetic_algorithm=genetic_algorithm, ant_colony=ant_colony, tabu_search=tabu_search)
