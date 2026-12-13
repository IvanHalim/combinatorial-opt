"""Explicit formats; reject unsupported TSPLIB metrics rather than mis-score them."""
import csv
import gzip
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
            if reading:
                raise ValueError("duplicate NODE_COORD_SECTION")
            reading = True
            continue
        if line.endswith("_SECTION"):
            raise ValueError(f"unsupported TSPLIB section: {line}")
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
            if len(pair) != 2:
                raise ValueError(f"invalid TSPLIB header: {line}")
            key, value = (part.strip() for part in pair)
            if key not in {"NAME", "COMMENT", "TYPE", "DIMENSION", "EDGE_WEIGHT_TYPE", "EDGE_WEIGHT_FORMAT",
                           "NODE_COORD_TYPE", "DISPLAY_DATA_TYPE"}:
                raise ValueError(f"unsupported TSPLIB header: {key}")
            if key != "COMMENT" and key in header:
                raise ValueError(f"duplicate TSPLIB header: {key}")
            header[key] = value
    if header.get("EDGE_WEIGHT_FORMAT", "FUNCTION") != "FUNCTION" or header.get("NODE_COORD_TYPE", "TWOD_COORDS") != "TWOD_COORDS":
        raise ValueError("only two-dimensional coordinate functions are supported")
    if header.get("DISPLAY_DATA_TYPE", "NO_DISPLAY") not in ("NO_DISPLAY", "COORD_DISPLAY"):
        raise ValueError("separate TSPLIB display data is unsupported")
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


def load_bundle(path):
    """Read a saved experiment bundle, including a compact gzip study."""
    path = Path(path)
    opener = gzip.open if path.suffix.lower() == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list) or not data["cases"]:
        raise ValueError("a saved experiment needs a nonempty cases list")
    return data


def save_bundle(cases, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(schema_version=2, cases=cases), indent=2, allow_nan=False), encoding="utf-8")
    return path


def export_csv(cases, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = ["instance", "instance_sha256", "problem", "algorithm", "method", "seed", "sense", "objective",
               "evaluations", "full_evaluations", "delta_checks", "budget", "elapsed_seconds", "reference_kind",
               "reference_value", "reference_status", "reference_gap_percent", "target", "target_hit",
               "target_evaluation", "target_seconds", "status", "stop_reason", "parameters"]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for case in cases:
            for run in case["runs"]:
                row = {k: run[k] for k in columns if k in run}
                row.update(instance=case["instance"]["name"], instance_sha256=case["instance_sha256"],
                           problem=case["instance"]["kind"], reference_kind=case["reference"]["kind"], reference_value=case["reference"]["value"],
                           reference_status=case["reference"].get("solver", {}).get("status"), target=case.get("target"),
                           parameters=json.dumps(run["parameters"], sort_keys=True))
                writer.writerow(row)
    return path
