"""Loopback-only educational app; CPU work is serialized and bounded."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
from .experiment import run_experiment
from .design import comparison_plan
from .instances import structured_problem
from .problems import demo_problem, integer
from .report import render_dashboard


def make_server(cases, port=8767):
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def send(self, status, value, content_type="application/json"):
            body = value.encode() if isinstance(value, str) else json.dumps(value, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.send(200, render_dashboard(cases, live=True), "text/html")
            elif self.path == "/api/health":
                self.send(200, {"status": "ok"})
            else:
                self.send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/api/run":
                self.send(404, {"error": "not found"})
                return
            allowed = {f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"}
            # A browser page on a different origin must not trigger local CPU work.
            if self.headers.get("Origin") not in allowed | {None}:
                self.send(403, {"error": "cross-origin requests are not allowed"})
                return
            if not lock.acquire(blocking=False):
                self.send(409, {"error": "an experiment is already running"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1 or length > 16384:
                    self.send(413, {"error": "request must be 1–16384 bytes"})
                    return
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError("request must be a JSON object")
                kind = data.get("kind", "tsp")
                limits = {"tsp": (2, 40), "knapsack": (1, 100), "jobshop": (1, 12)}
                if kind not in limits:
                    raise ValueError("unknown problem")
                size = integer(data.get("size", 12), "size", *limits[kind])
                # Avoid expensive exact reference work in the browser; 13–16-city
                # instances still use Held–Karp, with the explicit 16-city cap.
                budget = integer(data.get("budget", 1000), "budget", 1, 5000)
                seeds = data.get("seeds", [0, 1, 2])
                if not isinstance(seeds, list) or not 1 <= len(seeds) <= 5:
                    raise ValueError("use 1–5 solver seeds")
                seed = data.get("instance_seed", 7)
                structure = data.get("structure", "demo")
                problem = demo_problem(kind, size, seed) if structure == "demo" else structured_problem(kind, size, seed, structure)
                comparison = data.get("comparison", "original")
                if comparison not in ("original", "controlled"):
                    raise ValueError("comparison must be original or controlled")
                variants = comparison_plan()[kind]["variants"] if comparison == "controlled" else None
                result = run_experiment(problem, budget, seeds, variants=variants)
                result["metadata"].update(source="Local synthetic generator", design=dict(structure=structure, size=size, instance_seed=seed))
                self.send(200, result)
            except (ValueError, TypeError, KeyError, OverflowError) as exc:
                self.send(400, {"error": str(exc)})
            finally:
                lock.release()

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(cases, port=8767):
    server = make_server(cases, port)
    print(f"Combinatorial Opt → http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
