"""Candidate budgets, full objective calls, incumbents and elapsed search time."""
from dataclasses import asdict, dataclass, field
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
    full_evaluations: int = 1
    delta_checks: int = 0
    history_seconds: list = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)


class Search:
    def __init__(self, problem, algorithm, budget, seed=0, parameters=None, *, started=None, objective=None):
        self.started = time.perf_counter() if started is None else started
        integer(budget, "evaluation budget", 1, 1_000_000)
        integer(seed, "solver seed", 0, 2**32-1)
        self.problem, self.algorithm, self.budget = problem, algorithm, budget
        self.rng = random.Random(seed)
        self.parameters = dict(parameters or {}, seed=seed)
        self.objective = problem.evaluate if objective is None else objective
        self.evaluations = self.full_evaluations = self.delta_checks = 0
        self.best = math.inf if problem.sense == "min" else -math.inf
        self.solution, self.history = [], []
        self.history_seconds = []
        self.diagnostics = {}

    @property
    def remaining(self):
        return self.budget - self.evaluations

    def better(self, a, b):
        return a < b if self.problem.sense == "min" else a > b

    def evaluate(self, solution):
        if not self.remaining:
            raise RuntimeError("evaluation budget exhausted")
        value = self.objective(solution)
        if not math.isfinite(value):
            raise ValueError("objective must be finite")
        self.evaluations += 1
        self.full_evaluations += 1
        if self.better(value, self.best):
            self.best, self.solution = value, list(solution)
            self.history.append(dict(evaluations=self.evaluations, best=value))
            self.history_seconds.append(time.perf_counter()-self.started)
        return value

    def finish(self, reason="budget"):
        if not self.evaluations:
            raise RuntimeError("cannot return a search without a feasible solution")
        if self.history[-1]["evaluations"] != self.evaluations:
            self.history.append(dict(evaluations=self.evaluations, best=self.best))
            self.history_seconds.append(time.perf_counter()-self.started)
        return Result(self.algorithm, self.solution, self.best, self.problem.sense,
                      self.evaluations, self.budget, time.perf_counter()-self.started,
                      self.history, False, reason, self.parameters,
                      full_evaluations=self.full_evaluations, delta_checks=self.delta_checks,
                      history_seconds=self.history_seconds, diagnostics=self.diagnostics)


def exact_result(problem, algorithm, solution, started, work_units):
    value = problem.evaluate(solution)
    elapsed = time.perf_counter()-started
    return Result(algorithm, list(solution), value, problem.sense, 1, None,
                  elapsed, [dict(evaluations=1, best=value)], True, "proven_optimum",
                  {}, work_units, history_seconds=[elapsed])


def anneal(problem, initial, neighbor, budget=2000, seed=0, temperature=10.0, cooling_end=0.001,
           *, acceptance="metropolis", cooling="geometric", parameters=None, started=None, objective=None):
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("temperature must be positive and finite")
    if not 0 < cooling_end <= 1:
        raise ValueError("cooling_end must be in (0, 1]")
    if acceptance not in ("metropolis", "descent") or cooling not in ("geometric", "linear"):
        raise ValueError("use metropolis/descent acceptance and geometric/linear cooling")
    settings = dict(parameters or {}, temperature=temperature, cooling_end=cooling_end,
                    acceptance=acceptance, cooling=cooling)
    search = Search(problem, "simulated_annealing", budget, seed, settings, started=started, objective=objective)
    current = initial(search.rng) if callable(initial) else list(initial)
    value = search.evaluate(current)
    accepted = self_proposals = worsening_accepted = 0
    while search.remaining:
        progress = (search.evaluations-1)/max(1, budget-2)
        factor = cooling_end**progress if cooling == "geometric" else (1-progress) + progress*cooling_end
        temp = temperature * factor
        candidate = neighbor(current, search.rng)
        new_value = search.evaluate(candidate)
        self_proposals += candidate == current
        delta = new_value-value if problem.sense == "min" else value-new_value
        if delta <= 0 or (acceptance == "metropolis" and temp > 0 and search.rng.random() < math.exp(-delta/temp)):
            current, value = candidate, new_value
            accepted += 1
            worsening_accepted += delta > 0
    search.diagnostics.update(proposals=search.evaluations-1, self_proposals=self_proposals,
                              accepted=accepted, worsening_accepted=worsening_accepted)
    return search.finish()
