"""Verify witnesses, first-hit accounting and an independent replay of every untimed field."""
import argparse
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from combinatorial_opt.experiment import instance_hash, target_hit, gap_percent
from combinatorial_opt.io import load_bundle
from combinatorial_opt.problems import problem_from_dict, validate_schedule


def stable(value):
    clocks = {"history_seconds", "platform", "python", "seconds", "elapsed_seconds", "median_seconds",
              "target_seconds", "median_hit_seconds", "solver_seconds"}
    if isinstance(value, dict):
        return {k: stable(v) for k,v in value.items() if k not in clocks}
    if isinstance(value, list):
        return [stable(v) for v in value]
    return value


def check(case):
    p = problem_from_dict(case["instance"])
    assert instance_hash(p) == case["instance_sha256"]
    ref = case["reference"]
    if ref["kind"] == "best_known_feasible":
        assert p.evaluate(ref["solution"]) == ref["value"] >= ref["lower_bound"]
    elif "result" in ref:
        assert ref["result"]["optimal"] and p.evaluate(ref["result"]["solution"]) == ref["value"]
    elif "solver" in ref and ref["solver"]["incumbent"] is not None:
        assert validate_schedule(p, ref["solver"]["schedule"]) == ref["solver"]["incumbent"]
    for r in case["runs"]:
        if p.kind == "jobshop":
            schedule = p.decode(r["solution"], r["parameters"]["decoder"])
            assert schedule == r["schedule"]
            value = validate_schedule(p, schedule)
        else:
            value = p.evaluate(r["solution"])
        assert math.isclose(value, r["objective"], rel_tol=1e-12, abs_tol=1e-12)
        assert gap_percent(value,ref,p.sense) == r["reference_gap_percent"]
        assert 1 <= r["full_evaluations"] <= r["evaluations"] <= case["budget"]
        assert (r["evaluations"] == 1+r["delta_checks"] if r["parameters"].get("scoring") == "delta"
                else r["evaluations"] == r["full_evaluations"] and r["delta_checks"] == 0)
        history = r["history"]
        assert history[0]["evaluations"] == 1 and history[-1] == dict(evaluations=r["evaluations"], best=value)
        assert len(history) == len(r["history_seconds"])
        assert all(a["evaluations"] < b["evaluations"] for a,b in zip(history,history[1:]))
        objectives = [h["best"] for h in history]
        assert objectives == sorted(objectives,reverse=p.sense=="min")
        assert 0 <= r["history_seconds"][0] <= r["history_seconds"][-1] <= r["elapsed_seconds"]
        assert r["history_seconds"] == sorted(r["history_seconds"])
        first = next((i for i,h in enumerate(history) if target_hit(h["best"],case["target"],p.sense)),None)
        assert r["target_hit"] == (first is not None)
        assert r["target_evaluation"] == (None if first is None else history[first]["evaluations"])
        assert r["target_seconds"] == (None if first is None else r["history_seconds"][first])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recorded",type=Path)
    parser.add_argument("replay",type=Path,nargs="?")
    parser.add_argument("--legacy",action="store_true",help="compare v0.1 instance, reference and run contracts")
    args = parser.parse_args()
    data = load_bundle(args.recorded)
    if args.legacy:
        if not args.replay:
            parser.error("--legacy requires two bundles")
        total = 0
        for a,b in zip(data["cases"],load_bundle(args.replay)["cases"],strict=True):
            assert a["instance_sha256"] == b["instance_sha256"] and a["seeds"] == b["seeds"]
            assert all(a["reference"][k] == b["reference"][k] for k in ("kind","value"))
            for x,y in zip(a["runs"],b["runs"],strict=True):
                assert all(x[k] == y[k] for k in ("algorithm","seed","solution","objective","history","stop_reason",
                           "evaluations","budget","optimal","reference_gap_percent"))
                total += 1
        print(f"Verified {total} historical run contracts.")
        return
    for case in data["cases"]:
        check(case)
    if args.replay:
        replay = load_bundle(args.replay)
        for case in replay["cases"]:
            check(case)
        assert stable(data) == stable(replay), "non-timing fields differ"
    print(f"Verified {len(data['cases'])} cases and {sum(len(c['runs']) for c in data['cases'])} runs"
          + (" including replay." if args.replay else "."))


if __name__ == "__main__":
    main()
