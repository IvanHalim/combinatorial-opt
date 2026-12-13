import itertools
import random

import pytest
from combinatorial_opt import knapsack, tsp
from combinatorial_opt.core import anneal
from combinatorial_opt.experiment import gap_percent, run_experiment
from combinatorial_opt.io import read_tsplib
from combinatorial_opt.problems import Knapsack, TSP, demo_problem


@pytest.mark.parametrize("metric", ["euclidean", "EUC_2D"])
@pytest.mark.parametrize("n", [2, 3, 7])
def test_delta_on_every_segment_including_wrap_and_whole_tour(metric, n):
    points = ((0,0), (0,0), (2.5,0), (3,5), (4,2), (3,3), (1,1))
    p = TSP(points[:n], metric=metric)
    for seed in range(3):
        tour = random.Random(seed).sample(range(n), n)
        for i in range(n):
            for j in range(i,n):
                changed = tour[:i] + tour[i:j+1][::-1] + tour[j+1:]
                assert tsp.reversal_delta(p.distances,tour,i,j) == pytest.approx(p.evaluate(changed)-p.evaluate(tour), abs=1e-12)


@pytest.mark.parametrize("metric", ["euclidean", "EUC_2D"])
@pytest.mark.parametrize("cap", [1, 2, 47, 4000])
def test_delta_and_full_have_identical_search_with_audited_calls(metric, cap):
    p = TSP(demo_problem("tsp", 16, 83).points, metric=metric)
    class Counted:
        def __init__(self):
            self.calls = 0
        def __getattr__(self, name):
            return getattr(p,name)
        def evaluate(self,tour):
            self.calls += 1
            return p.evaluate(tour)
    counted = Counted()
    fast = tsp.two_opt(counted, cap, scoring="delta")
    slow = tsp.two_opt(p, cap)
    assert (fast.solution,fast.history,fast.stop_reason) == (slow.solution,slow.history,slow.stop_reason)
    assert fast.evaluations == slow.evaluations == fast.delta_checks + 1
    assert counted.calls == fast.full_evaluations <= fast.evaluations
    if cap >= 47:
        assert fast.full_evaluations < fast.evaluations


def test_soft_deadline_keeps_charged_initial_incumbent():
    r = tsp.two_opt(demo_problem(), 2000, scoring="delta", time_limit_seconds=1e-12)
    assert r.evaluations == r.full_evaluations == 1 and r.stop_reason == "time_limit"


def test_annealing_temperature_underflow_has_zero_worsening_probability():
    p = Knapsack((1,), (1,), 1)
    r = knapsack.simulated_annealing(p, 5, seed=0, temperature=5e-324)
    assert r.objective == 1 and r.evaluations == 5 and r.diagnostics["worsening_accepted"] == 0


@pytest.mark.parametrize("cooling,expected", [("geometric",1),("linear",2)])
def test_metropolis_uses_current_value_and_declared_schedule(monkeypatch, cooling, expected):
    # Each candidate removes one item. Progress is 0, 1/2, 1, starting at T=2 and ending at 0.2.
    p = Knapsack((1,1,1), (1,1,1), 3)
    monkeypatch.setattr(random.Random,"random",lambda self: 0.35)
    def remove(current,rng):
        candidate = current.copy()
        candidate[candidate.index(1)] = 0
        return candidate
    r = anneal(p,[1,1,1],remove,4,0,2.0,0.1,cooling=cooling)
    assert r.diagnostics["worsening_accepted"] == expected
    assert r.objective == 3 and r.evaluations == 4


def test_density_projection_and_reachable_feasible_move_graph():
    p = Knapsack((10,20,30), (60,100,120), 50)
    parent = [1,1,0]
    assert knapsack.repair(p,[1,1,1]) == parent
    class Choices:
        def __init__(self,choices):
            self.choices = iter(choices)
        def choice(self,values):
            i = next(self.choices)
            return values[i % len(values)]
    states = {bits for bits in itertools.product(range(2),repeat=3) if sum(w*x for w,x in zip(p.weights,bits)) <= 50}
    edges = {bits:{tuple(knapsack.feasible_move(p,list(bits),Choices(draws)))
                   for draws in itertools.product(range(3), repeat=3)} for bits in states}
    for start in states:
        reached,stack = {start},[start]
        while stack:
            nxt = edges[stack.pop()] - reached
            reached.update(nxt)
            stack.extend(nxt)
        assert reached == states
    assert (0,1,1) in edges[tuple(parent)]


def test_ant_system_evaporates_and_reinforces_both_orientations(monkeypatch):
    p = TSP(((0,0),(1,0),(1,1),(0,1)))
    observations = []
    def choose(self, cities, weights, k):
        observations.append(list(weights))
        return [cities[0]]
    monkeypatch.setattr(random.Random, "choices", choose)
    tsp.ant_colony(p,3, ants=1, alpha=1, beta=0, evaporation=0.5)
    assert observations[0] == [1,1,1]
    # After one perimeter, edges 0-1 and 0-3 have 0.5+1/4; unused 0-2 has 0.5.
    assert observations[3] == pytest.approx([1,2/3,1])


def test_left_to_right_order_fill(monkeypatch):
    monkeypatch.setattr(random.Random,"sample",lambda self,seq,k: [2,3])
    assert tsp.order_crossover([0,1,2,3,4,5],[0,4,3,5,2,1],random.Random()) == [0,4,2,3,5,1]


def test_tabu_tenure_blocks_the_inverse_and_releases_memory(monkeypatch):
    # Only one non-anchor swap. After taking it, the inverse is forbidden. With no admissible
    # option the memory is cleared and the next iteration scores the same inverse again.
    p = TSP(((0,0),(1,0),(0,1)), metric="EUC_2D")
    tours = []
    original = TSP.evaluate
    def logged(self,tour):
        tours.append(list(tour))
        return original(self,tour)
    monkeypatch.setattr(TSP,"evaluate",logged)
    result = tsp.tabu_search(p,5,tenure=2,candidates=1)
    assert tours == [[0,1,2],[0,2,1],[0,1,2],[0,1,2],[0,2,1]]
    assert result.evaluations == len(tours)


@pytest.mark.parametrize("extra", ["FIXED_EDGES_SECTION\n1 2\n-1\n", "EDGE_WEIGHT_SECTION\n", "EDGE_WEIGHT_FORMAT: FULL_MATRIX\n",
                                    "TYPE: TSP\n", "NODE_COORD_TYPE: THREED_COORDS\n"])
def test_tsplib_rejects_ignored_constraints_and_ambiguous_headers(extra):
    text = "TYPE: TSP\nEDGE_WEIGHT_TYPE: EUC_2D\nDIMENSION: 2\n"+extra+"NODE_COORD_SECTION\n2 2.5 0\n1 0 0\nEOF"
    with pytest.raises(ValueError):
        read_tsplib(text)


def test_signed_reference_gap_and_explicit_censoring():
    assert gap_percent(9,dict(kind="best_known_feasible",value=10),"min") == -10
    with pytest.raises(ValueError):
        gap_percent(9,dict(kind="lower_bound",value=10),"min")
    p = Knapsack((10,20,30),(60,100,120),50)
    case = run_experiment(p,5,[3,4],algorithms=["greedy"])
    row = case["runs"][0]
    assert not row["target_hit"] and row["target_evaluation"] is None and row["target_seconds"] is None
    assert case["summary"][0]["target_hits"] == 0 and case["summary"][0]["median_hit_seconds"] is None
    hit = run_experiment(p,20,[0],algorithms=["greedy"],target=160)["runs"][0]
    assert hit["target_hit"] and hit["target_evaluation"] == 1 and 0 <= hit["target_seconds"] <= hit["elapsed_seconds"]


def test_tabu_aspiration_admits_forbidden_city_pair_when_it_beats_incumbent(monkeypatch):
    p = TSP(tuple((i,0) for i in range(5)))
    draws = iter([[(1,2)],[(2,3)],[(1,3)],[(3,4)]])
    monkeypatch.setattr(random.Random,"sample",lambda *args: next(draws))
    tours = []
    expected = [(0,1,2,3,4),(0,2,1,3,4),(0,2,3,1,4),(0,1,3,2,4),(0,1,3,4,2)]
    costs = dict(zip(expected,[10,12,11,5,8]))
    def score(self,tour):
        tours.append(tuple(tour))
        return costs.get(tuple(tour),20)
    monkeypatch.setattr(TSP,"evaluate",score)
    result = tsp.tabu_search(p,5,tenure=7,candidates=1)
    assert tours == expected and result.objective == 5


def test_ga_scores_children_once_and_keeps_scored_elite(monkeypatch):
    p = demo_problem("tsp",8,1)
    parents = []
    def record(a,b,rng):
        parents.append((tuple(a),tuple(b)))
        return list(a)
    monkeypatch.setattr(tsp,"order_crossover",record)
    result = tsp.genetic_algorithm(p,9,seed=4,population=3,mutation_rate=0)
    # A size-three tournament covers the whole population. Copying its winner keeps that score.
    assert len(parents) == 6 and result.evaluations == 9
    assert all(a == b == tuple(result.solution) for a,b in parents)


def test_timing_includes_construction_before_first_score(monkeypatch):
    clock = [10.]
    monkeypatch.setattr(tsp.time, "perf_counter", lambda: clock[0])
    construct = tsp.nearest_tour
    def timed_initialization(p):
        clock[0] += 2
        return construct(p)
    monkeypatch.setattr(tsp, "nearest_tour", timed_initialization)
    result = tsp.simulated_annealing(demo_problem("tsp",8),1)
    assert result.elapsed_seconds == 2 and result.history_seconds == [2]


@pytest.mark.parametrize("kwargs", [dict(parameters=[]),dict(parameters={"two_opt":1}),dict(variants={"bad":"two_opt"}),
                                   dict(variants={"bad":("missing",{})})])
def test_invalid_experiment_settings_have_clear_error(kwargs):
    with pytest.raises(ValueError):
        run_experiment(demo_problem("tsp",5),10,[0],**kwargs)
