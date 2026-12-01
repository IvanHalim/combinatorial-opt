"""Explicit formats; reject unsupported TSPLIB metrics rather than mis-score them."""
import csv
import json
from pathlib import Path
from .problems import TSP, problem_from_dict


def read_tsplib(text):
    header, rows, reading = {}, [], False
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line == "EOF":
            break
        if line == "NODE_COORD_SECTION":
            reading = True
            continue
        if reading:
            parts = line.split()
            if len(parts) != 3:
                raise ValueError("expected TSPLIB node_id x y")
            try:
                rows.append((int(parts[0]), float(parts[1]), float(parts[2])))
            except ValueError as exc:
                raise ValueError("invalid TSPLIB coordinate row") from exc
        else:
            pair = line.split(":", 1) if ":" in line else line.split(None, 1)
            if len(pair) == 2:
                header[pair[0].strip()] = pair[1].strip()
    if header.get("TYPE") != "TSP" or header.get("EDGE_WEIGHT_TYPE") != "EUC_2D":
        raise ValueError("only symmetric TYPE TSP with EDGE_WEIGHT_TYPE EUC_2D is supported")
    try:
        n = int(header["DIMENSION"])
    except (KeyError, ValueError) as exc:
        raise ValueError("missing or invalid DIMENSION") from exc
    if len(rows) != n or sorted(r[0] for r in rows) != list(range(1, n+1)):
        raise ValueError("node IDs must cover 1..DIMENSION exactly once")
    return TSP(tuple((x, y) for _, x, y in sorted(rows)), header.get("NAME", "TSPLIB import"), "EUC_2D")


def load_instance(path):
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    return read_tsplib(text) if path.suffix.lower() == ".tsp" else problem_from_dict(json.loads(text))


def save_bundle(cases, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(schema_version=1, cases=cases), indent=2, allow_nan=False), encoding="utf-8")
    return path


def export_csv(cases, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = ["instance", "instance_sha256", "problem", "algorithm", "seed", "sense", "objective", "evaluations", "budget", "elapsed_seconds", "reference_kind", "reference_value", "reference_gap_percent", "stop_reason"]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for case in cases:
            for run in case["runs"]:
                row = {k: run[k] for k in columns if k in run}
                row.update(instance=case["instance"]["name"], instance_sha256=case["instance_sha256"],
                           problem=case["instance"]["kind"], reference_kind=case["reference"]["kind"], reference_value=case["reference"]["value"])
                writer.writerow(row)
    return path
