from collections import defaultdict
import itertools
from pathlib import Path
import sys

import pytest
from combinatorial_opt.cp_reference import cp_reference, solve_cp_sat
from combinatorial_opt.experiment import run_experiment
from combinatorial_opt.io import load_instance
from combinatorial_opt.problems import JobShop, validate_schedule
from combinatorial_opt.scheduling import critical_moves

ROOT = Path(__file__).resolve().parents[1]
MODELS = [
    JobShop((((0,5),(1,3)), ((1,2),(0,2)))),
    JobShop((((0,2),(0,3)), ((1,4),(0,2)), ((1,1),))),
    JobShop((((0,1),),)),
]


def machine_order_optimum(problem):
    """Enumerate disjunctive machine orders, reject cycles, and solve DAG longest paths."""
    durations, machine_tasks, job_arcs = {}, defaultdict(list), []
    for j,job in enumerate(problem.jobs):
        for k,(m,d) in enumerate(job):
            durations[j,k] = d
            machine_tasks[m].append((j,k))
            if k:
                job_arcs.append(((j,k-1),(j,k)))
    makespans = []
    for orders in itertools.product(*(itertools.permutations(tasks) for tasks in machine_tasks.values())):
        arcs = job_arcs + [arc for order in orders for arc in zip(order,order[1:])]
        end = {}
        while len(end) < len(durations):
            ready = [v for v in durations if v not in end and all(a in end for a,b in arcs if b==v)]
            if not ready:
                break
            for v in ready:
                end[v] = durations[v] + max((end[a] for a,b in arcs if b==v), default=0)
        if len(end) == len(durations):
            makespans.append(max(end.values()))
    return min(makespans)


@pytest.mark.parametrize("p",MODELS)
def test_every_decoder_and_critical_move_feasible_against_machine_enumeration(p):
    optimum = machine_order_optimum(p)
    for decoder in ["append","insertion"]:
        values = []
        for order in set(itertools.permutations(p.tokens)):
            schedule = p.decode(order,decoder)
            values.append(validate_schedule(p,schedule))
            assert p.evaluate(order,decoder) == values[-1]
            canonical,moves = critical_moves(schedule)
            for before,take in moves:
                proposed = canonical.copy()
                proposed.insert(before,proposed.pop(take))
                assert validate_schedule(p,p.decode(proposed,decoder)) >= optimum
        assert min(values) == optimum >= p.lower_bound()


def test_gap_insertion_and_export_use_scored_decoder():
    p = MODELS[0]
    assert p.evaluate(p.tokens,"append") == 12 and p.evaluate(p.tokens,"insertion") == 8
    variants = dict(append=("job_order",{}),insert=("job_order",dict(decoder="insertion")))
    case = run_experiment(p,20,[0,1],variants=variants)
    assert [validate_schedule(p,r["schedule"]) for r in case["runs"]] == [12,8]
    assert [r["evaluations"] for r in case["runs"]] == [1,1]


@pytest.mark.parametrize("damage", ["precedence","overlap","duration","machine","missing","duplicate","negative"])
def test_verifier_detects_infeasible_or_partial_schedule(damage):
    p = MODELS[0]
    ops = p.decode(p.tokens)
    if damage=="precedence": ops[1].update(start=0,end=3)
    if damage=="overlap": ops[2].update(start=7,end=9)
    if damage=="duration": ops[0]["end"] += 1
    if damage=="machine": ops[0]["machine"] = 5
    if damage=="missing": ops.pop()
    if damage=="duplicate": ops.append(ops[0])
    if damage=="negative": ops[0].update(start=-1,end=4)
    with pytest.raises(ValueError):
        validate_schedule(p,ops)


@pytest.mark.parametrize("status,incumbent,bound", [("UNKNOWN",None,0),("FEASIBLE",12,7),("OPTIMAL",8,8)])
def test_reference_status_preserves_incumbent_and_bound(status,incumbent,bound):
    p = MODELS[0]
    ref = cp_reference(p,dict(status=status,incumbent=incumbent,best_bound=bound))
    assert ref["kind"] == ("optimum" if status=="OPTIMAL" else "lower_bound")
    assert ref["value"] == 8 and ref["solver"]["incumbent"] == incumbent
    for invalid in ["MODEL_INVALID","INFEASIBLE"]:
        with pytest.raises(ValueError,match=invalid):
            cp_reference(p,dict(status=invalid))


@pytest.mark.parametrize("p",MODELS)
def test_independent_cp_model_and_no_incumbent_on_short_limit(p):
    pytest.importorskip("ortools")
    info = solve_cp_sat(p,2)
    assert info["status"] == "OPTIMAL"
    assert info["incumbent"] == info["best_bound"] == machine_order_optimum(p) == validate_schedule(p,info["schedule"])
    ft06 = load_instance(ROOT/"examples/public/ft06.json")
    timed = solve_cp_sat(ft06,1e-9)
    assert timed["status"] == "UNKNOWN" and timed["incumbent"] is None and timed["schedule"] is None
    assert cp_reference(ft06,timed)["kind"] == "lower_bound"


def test_optional_dependency_absent(monkeypatch):
    monkeypatch.setitem(sys.modules,"ortools",None)
    with pytest.raises(ValueError,match="reference"):
        solve_cp_sat(MODELS[0],1)
    assert run_experiment(MODELS[0],10,[0])["reference"]["kind"] == "lower_bound"


def test_cp_sat_first_feasible_solution_retains_witness_and_lower_bound(monkeypatch):
    cp_model = pytest.importorskip("ortools.sat.python.cp_model")
    solve = cp_model.CpSolver.solve
    def stop_after_incumbent(self, model):
        self.parameters.stop_after_first_solution = True
        return solve(self, model)
    monkeypatch.setattr(cp_model.CpSolver,"solve",stop_after_incumbent)
    p = load_instance(ROOT/"examples/public/ft06.json")
    info = solve_cp_sat(p,5)
    assert info["status"] in ("FEASIBLE","OPTIMAL")
    assert validate_schedule(p,info["schedule"]) == info["incumbent"] >= 55 >= info["best_bound"]
    ref = cp_reference(p,info)
    if info["status"] == "FEASIBLE":
        assert ref["kind"] == "lower_bound" and ref["value"] <= 55
    else:
        assert ref["kind"] == "optimum" and ref["value"] == 55
