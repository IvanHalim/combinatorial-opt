"""One objective-evaluation accounting contract for every heuristic."""
from dataclasses import asdict, dataclass
import math
import random
import time
from .problems import integer


@dataclass
class Result:
    algorithm: str
    solution: list
    objective: float
    sense: str
    evaluations: int
    budget: int | None
    elapsed_seconds: float
    history: list
    optimal: bool
    stop_reason: str
    parameters: dict
    work_units: int = 0

    def to_dict(self):
        return asdict(self)


class Search:
    def __init__(self, problem, algorithm, budget, seed=0, parameters=None):
        integer(budget, "evaluation budget", 1, 1_000_000)
        integer(seed, "solver seed", 0, 2**32-1)
        self.problem, self.algorithm, self.budget = problem, algorithm, budget
        self.rng = random.Random(seed)
        self.parameters = dict(parameters or {}, seed=seed)
        self.evaluations = 0
        self.best = math.inf if problem.sense == "min" else -math.inf
        self.solution, self.history = [], []
        self.started = time.perf_counter()

    @property
    def remaining(self):
        return self.budget - self.evaluations

    def better(self, a, b):
        return a < b if self.problem.sense == "min" else a > b

    def evaluate(self, solution):
        if not self.remaining:
            raise RuntimeError("evaluation budget exhausted")
        value = self.problem.evaluate(solution)
        if not math.isfinite(value):
            raise ValueError("objective must be finite")
        self.evaluations += 1
        if self.better(value, self.best):
            self.best, self.solution = value, list(solution)
            self.history.append(dict(evaluations=self.evaluations, best=value))
        return value

    def finish(self, reason="budget"):
        if not self.evaluations:
            raise RuntimeError("cannot return a search without a feasible solution")
        if self.history[-1]["evaluations"] != self.evaluations:
            self.history.append(dict(evaluations=self.evaluations, best=self.best))
        return Result(self.algorithm, self.solution, self.best, self.problem.sense,
                      self.evaluations, self.budget, time.perf_counter()-self.started,
                      self.history, False, reason, self.parameters)


def exact_result(problem, algorithm, solution, started, work_units):
    value = problem.evaluate(solution)
    return Result(algorithm, list(solution), value, problem.sense, 1, None,
                  time.perf_counter()-started, [dict(evaluations=1, best=value)],
                  True, "proven_optimum", {}, work_units)


def anneal(problem, initial, neighbor, budget=2000, seed=0, temperature=10.0, cooling_end=0.001):
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("temperature must be positive and finite")
    if not 0 < cooling_end <= 1:
        raise ValueError("cooling_end must be in (0, 1]")
    search = Search(problem, "simulated_annealing", budget, seed,
                    dict(temperature=temperature, cooling_end=cooling_end))
    current = list(initial)
    value = search.evaluate(current)
    while search.remaining:
        progress = (search.evaluations-1)/max(1, budget-2)
        temp = temperature * cooling_end**progress
        candidate = neighbor(current, search.rng)
        new_value = search.evaluate(candidate)
        delta = new_value-value if problem.sense == "min" else value-new_value
        if delta <= 0 or search.rng.random() < math.exp(-delta/temp):
            current, value = candidate, new_value
    return search.finish()
