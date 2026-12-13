"""Rebuild the distributed FT06 instance from the two literal matrices in a pinned source."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
URL = "https://raw.githubusercontent.com/google/or-tools/v9.12/examples/python/jobshop_ft06_distance_sat.py"
SHA256 = "336c0ac395b70a3cb562bb3cedf11dcb0c3a3501c28f01b926f81a19d90e52b7"


def extract(raw):
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("source digest differs from pinned v9.12 example")
    matrices = {}
    for node in ast.walk(ast.parse(raw)):
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            key = node.targets[0].id
            if key in ("durations", "machines"):
                matrices[key] = ast.literal_eval(node.value)
    jobs = [list(zip(route, durations, strict=True)) for route, durations in
            zip(matrices["machines"], matrices["durations"], strict=True)]
    return dict(kind="jobshop", name="FT06 · Fisher–Thompson · 6 × 6", jobs=jobs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="local copy of the pinned Python source")
    parser.add_argument("--out", type=Path, default=ROOT/"examples/public/ft06.json")
    args = parser.parse_args()
    raw = args.source.read_bytes() if args.source else urlopen(URL, timeout=20).read()
    args.out.write_text(json.dumps(extract(raw), indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    print(args.out)
