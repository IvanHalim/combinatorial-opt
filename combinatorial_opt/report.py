"""A self-contained, offline viewer using the same template as the local app."""
import json
from pathlib import Path


def render_dashboard(cases, live=False):
    template = (Path(__file__).parent / "web" / "index.html").read_text(encoding="utf-8")
    payload = json.dumps(dict(schema_version=2, cases=cases, live=live), allow_nan=False, separators=(",", ":"))
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return template.replace("__EXPERIMENT_DATA__", payload)


def save_dashboard(cases, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_dashboard(cases), encoding="utf-8")
    return path
