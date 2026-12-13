"""Named controls shared by the study runner and the live app."""
import json
from pathlib import Path


def comparison_plan():
    return json.loads(Path(__file__).with_name("comparisons.json").read_text(encoding="utf-8"))
