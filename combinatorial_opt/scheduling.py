"""Precedence-preserving job permutations, dispatch rules and annealing."""
from .core import Search, anneal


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


def shortest_processing_time(problem, budget=2000, seed=0):
    search = Search(problem, "shortest_processing_time", budget, seed)
    search.evaluate(dispatch_order(problem))
    return search.finish("constructed")


def job_order(problem, budget=2000, seed=0):
    search = Search(problem, "job_order", budget, seed)
    search.evaluate(dispatch_order(problem, "job_order"))
    return search.finish("constructed")


def random_search(problem, budget=2000, seed=0):
    search = Search(problem, "random_search", budget, seed)
    while search.remaining:
        order = problem.tokens
        search.rng.shuffle(order)
        search.evaluate(order)
    return search.finish()


def simulated_annealing(problem, budget=2000, seed=0, temperature=None, cooling_end=0.001):
    def neighbor(current, rng):
        candidate = current.copy()
        if len(candidate) > 1:
            i, j = rng.sample(range(len(candidate)), 2)
            candidate[i], candidate[j] = candidate[j], candidate[i]
        return candidate
    temperature = max(1.0, problem.lower_bound()*0.25) if temperature is None else temperature
    return anneal(problem, dispatch_order(problem), neighbor, budget, seed, temperature, cooling_end)


ALGORITHMS = dict(job_order=job_order, shortest_processing_time=shortest_processing_time,
                  random_search=random_search, simulated_annealing=simulated_annealing)
