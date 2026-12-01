import itertools
import math
import random
import pytest
from combinatorial_opt import tsp, knapsack, scheduling
from combinatorial_opt.problems import TSP, Knapsack, JobShop, demo_problem, problem_from_dict
from combinatorial_opt.core import Search
from combinatorial_opt.experiment import run_experiment, reference_for, gap_percent
from combinatorial_opt.io import read_tsplib


@pytest.mark.parametrize("n", [2, 3, 5, 7, 8])
@pytest.mark.parametrize("seed", [0, 19])
def test_held_karp_against_independent_enumeration(n, seed):
    p = demo_problem("tsp", n, seed)
    brute = min(sum(p.distances[t[i-1]][t[i]] for i in range(n))
                for tail in itertools.permutations(range(1, n)) for t in [(0,)+tail])
    result = tsp.held_karp(p)
    assert result.objective == pytest.approx(brute)
    assert p.evaluate(result.solution) == pytest.approx(brute)
    assert result.optimal and result.budget is None


@pytest.mark.parametrize("seed", range(6))
def test_knapsack_dp_against_enumeration(seed):
    p = demo_problem("knapsack", 9, seed)
    brute = max(sum(v*x for v, x in zip(p.values, bits)) for bits in itertools.product([0,1], repeat=9)
                if sum(w*x for w, x in zip(p.weights, bits)) <= p.capacity)
    result = knapsack.dynamic_programming(p)
    assert result.objective == brute == p.evaluate(result.solution)


class Counted:
    def __init__(self, problem):
        self.problem, self.calls = problem, 0
    def __getattr__(self, name):
        return getattr(self.problem, name)
    def evaluate(self, solution):
        self.calls += 1
        return self.problem.evaluate(solution)


METHODS = [(kind, name) for kind, module in [("tsp", tsp), ("knapsack", knapsack), ("jobshop", scheduling)] for name in module.ALGORITHMS]


@pytest.mark.parametrize("kind,name", METHODS)
@pytest.mark.parametrize("budget", [1, 2, 37])
def test_budget_feasibility_incumbents_and_reproducibility(kind, name, budget):
    p = demo_problem(kind, 6)
    counted = Counted(p)
    function = {"tsp": tsp, "knapsack": knapsack, "jobshop": scheduling}[kind].ALGORITHMS[name]
    result = function(counted, budget=budget, seed=42)
    assert result.evaluations == counted.calls <= budget
    assert result.evaluations >= 1
    assert result.objective == pytest.approx(p.evaluate(result.solution))
    assert result.history[-1]["best"] == result.objective
    assert result.history[-1]["evaluations"] == result.evaluations
    values = [h["best"] for h in result.history]
    assert values == sorted(values, reverse=p.sense=="min")
    repeat = function(p, budget=budget, seed=42)
    assert result.solution == repeat.solution
    assert result.history == repeat.history
    assert result.objective == repeat.objective


@pytest.mark.parametrize("name", list(tsp.ALGORITHMS))
@pytest.mark.parametrize("n", [2, 5])
def test_coincident_cities_and_small_routes(name, n):
    p = TSP(tuple((1,1) for _ in range(n)))
    result = tsp.ALGORITHMS[name](p, budget=31)
    assert result.objective == 0
    assert sorted(result.solution) == list(range(n))


def test_two_opt_finishes_at_checked_local_optimum():
    p = demo_problem("tsp", 10)
    r = tsp.two_opt(p, 10000)
    assert r.stop_reason == "local_optimum"
    for i, j in itertools.combinations(range(1, 10), 2):
        t = r.solution
        candidate = t[:i]+list(reversed(t[i:j+1]))+t[j+1:]
        assert p.evaluate(candidate) >= r.objective-1e-10


def test_crossover_preserves_all_cities():
    rng = random.Random(11)
    for _ in range(100):
        a, b = [[0]+rng.sample(range(1,15),14) for _ in range(2)]
        child = tsp.order_crossover(a,b,rng)
        assert child[0] == 0 and sorted(child) == list(range(15))


@pytest.mark.parametrize("capacity", [0, 3, 50])
def test_knapsack_zero_and_unused_capacity(capacity):
    p = Knapsack((5,8), (0,10), capacity)
    for algorithm in knapsack.ALGORITHMS.values():
        result = algorithm(p, budget=40)
        assert result.objective <= knapsack.dynamic_programming(p).objective
        assert p.evaluate(result.solution) == result.objective


def test_greedy_is_not_claimed_optimal():
    p = Knapsack((10,20,30), (60,100,120), 50)
    assert knapsack.greedy(p).objective == 160
    assert knapsack.dynamic_programming(p).objective == 220
    assert not knapsack.greedy(p).optimal


def assert_schedule(p, order):
    ops = p.decode(order)
    assert len(ops) == len(p.tokens)
    for j, job in enumerate(p.jobs):
        sequence = sorted((op for op in ops if op["job"] == j), key=lambda op: op["operation"])
        for k, op in enumerate(sequence):
            assert op["end"]-op["start"] == job[k][1]
            assert op["machine"] == job[k][0]
            if k:
                assert sequence[k-1]["end"] <= op["start"]
    for m in {op["machine"] for op in ops}:
        sequence = sorted((op for op in ops if op["machine"] == m), key=lambda op: op["start"])
        assert all(a["end"] <= b["start"] for a,b in zip(sequence,sequence[1:]))
    assert p.evaluate(order) >= p.lower_bound()


def test_all_small_job_sequences_feasible_and_reference_not_overstated():
    p = JobShop((((0,3),(1,2),(2,2)), ((0,2),(2,1),(1,4)), ((1,4),(2,3))))
    orders = set(itertools.permutations(p.tokens))
    for order in orders:
        assert_schedule(p, order)
    assert min(p.evaluate(o) for o in orders) == 11
    assert reference_for(p)["kind"] == "lower_bound"


def test_single_operation_and_repeated_machine():
    for p in [JobShop((((0,3),),)), JobShop((((0,2),(0,3)), ((0,1),(1,4))))]:
        for fn in scheduling.ALGORITHMS.values():
            result = fn(p, 40)
            assert_schedule(p, result.solution)


@pytest.mark.parametrize("bad", [-1,0,True,1.5])
def test_invalid_budget(bad):
    with pytest.raises(ValueError):
        tsp.two_opt(demo_problem(), bad)


def test_invalid_inputs_rejected():
    constructors = [lambda:TSP(((float('nan'),0),(1,2))), lambda:TSP(((0,0),)),
                    lambda:Knapsack((0,), (1,), 1), lambda:Knapsack((1,),(-1,),2),
                    lambda:JobShop((((0,0),),)), lambda:problem_from_dict({"kind":"unknown"})]
    for fn in constructors:
        with pytest.raises(ValueError): fn()
    with pytest.raises(ValueError): demo_problem().evaluate([0,0])
    with pytest.raises(ValueError): Knapsack((5,), (3,), 0).evaluate([1])
    with pytest.raises(ValueError): JobShop((((0,1),),)).evaluate([0,0])
    with pytest.raises(ValueError): tsp.held_karp(demo_problem("tsp",17))
    with pytest.raises(ValueError): knapsack.dynamic_programming(Knapsack((100000,)*30,(5,)*30,100000))
    with pytest.raises(ValueError): tsp.simulated_annealing(demo_problem(), temperature=0)
    with pytest.raises(ValueError): tsp.ant_colony(demo_problem(), evaporation=1)
    with pytest.raises(ValueError): tsp.genetic_algorithm(demo_problem(), population=1)


def test_rng_is_local():
    random.seed(812)
    before = random.getstate()
    tsp.ant_colony(demo_problem(), budget=60, seed=9)
    assert random.getstate() == before


def test_tsplib_rounding_and_contract():
    text = 'NAME: handmade\nTYPE: TSP\nDIMENSION: 2\nEDGE_WEIGHT_TYPE: EUC_2D\nNODE_COORD_SECTION\n2 2.5 0\n1 0 0\nEOF'
    p = read_tsplib(text)
    assert p.evaluate([0,1]) == 6  # TSPLIB rounds half up, unlike Python round(2.5).
    for bad in [text.replace('EUC_2D','GEO'), text.replace('TYPE: TSP','TYPE: ATSP'), text.replace('2 2.5','1 2.5')]:
        with pytest.raises(ValueError): read_tsplib(bad)


def test_reference_bounds_and_zero_gap():
    p = demo_problem("tsp",17)
    ref = reference_for(p)
    assert ref['kind'] == 'lower_bound' and ref['value'] <= tsp.nearest_neighbor(p).objective
    p = Knapsack((100000,)*30, tuple(range(30)), 100000)
    assert reference_for(p)['kind'] == 'upper_bound'
    assert reference_for(p)['value'] >= knapsack.greedy(p).objective
    assert gap_percent(0, {'value':0}, 'max') == 0
    assert gap_percent(1, {'value':0}, 'min') is None


def test_experiment_statistics_and_metadata():
    p = demo_problem("tsp",6)
    case = run_experiment(p, 41, seeds=[1,2,3], algorithms=['nearest_neighbor','simulated_annealing'])
    assert len(case['runs']) == 4
    assert len(case['instance_sha256']) == 64
    assert case['summary'][0]['runs'] == 1
    assert case['summary'][1]['runs'] == 3
    assert all(r['reference_gap_percent'] >= 0 for r in case['runs'])
    for seeds in [[], [0,0], [-1]]:
        with pytest.raises(ValueError): run_experiment(p, seeds=seeds)
    with pytest.raises(ValueError): run_experiment(p, algorithms=['bogus'])
    with pytest.raises(ValueError): run_experiment(p, algorithms=['two_opt'], parameters={'two_opt':{'typo':3}})
