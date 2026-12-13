"""Execute the actual notebook in fresh project and standalone processes."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT/"Build_Combinatorial_Opt_Step_by_Step.ipynb"


def worker(mode, write_outputs, require_absent):
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.utils.capture import capture_output
    import nbformat
    sys.path.insert(0, str(Path.cwd()))
    installed = importlib.util.find_spec("combinatorial_opt") is not None
    if mode == "standalone":
        if require_absent and installed:
            raise RuntimeError("standalone interpreter can import the package")
        sys.modules["combinatorial_opt"] = None
    notebook = json.loads(NOTEBOOK.read_text())
    shell = InteractiveShell.instance()
    connections = []
    def audit(event, args):
        if event == "socket.connect":
            connections.append(str(args[1]))
    sys.addaudithook(audit)
    count, log, start = 0, [], time.perf_counter()
    for index, cell in enumerate(notebook["cells"]):
        if cell["cell_type"] != "code":
            continue
        with capture_output() as captured:
            result = shell.run_cell(cell["source"], store_history=True)
        error = result.error_before_exec or result.error_in_exec
        if error:
            raise RuntimeError(f"Cell {index+1}: {error}\n{captured.stdout}\n{captured.stderr}")
        count += 1
        cell.update(execution_count=count, outputs=[])
        for name, value in [("stdout", captured.stdout), ("stderr", captured.stderr)]:
            if value:
                cell["outputs"].append(dict(output_type="stream", name=name, text=value))
                log.append(value)
        for output in captured.outputs:
            cell["outputs"].append(dict(output_type="display_data", data=output.data, metadata=output.metadata))
    marker = "Package cross-check passed" if mode == "project" else "Standalone notebook:"
    assert marker in "\n".join(log)
    ns = shell.user_ns
    assert len(ns["cases"]) == 3 and ns["START_LOCAL_APP"] is False and ns["exact"].optimal
    payload = re.search(r'<script id="experiment-data" type="application/json">(.*?)</script>', ns["dashboard_path"].read_text(), re.S)
    data = json.loads(payload.group(1))
    assert data["cases"] == json.loads(json.dumps(ns["cases"])) and data["live"] is False
    assert not connections, connections
    nbformat.validate(nbformat.from_dict(notebook))
    if write_outputs:
        NOTEBOOK.write_text(json.dumps(notebook, indent=1, ensure_ascii=False)+"\n")
    return dict(mode=mode, status="passed", code_cells=count, execution="fresh IPython",
                explanation_cells=sum(c["cell_type"]=="markdown" for c in notebook["cells"]),
                svg_outputs=sum("image/svg+xml" in o.get("data", {}) for c in notebook["cells"] for o in c.get("outputs", [])),
                schema_validation="passed", dashboard_json_roundtrip="passed", socket_connect_events=len(connections),
                package_available_before_mask=installed, package_comparisons=ns.get("comparisons", 0),
                seconds=round(time.perf_counter()-start, 2))


def kernel_worker(mode, require_absent):
    import nbformat
    from jupyter_client import KernelManager
    from nbclient import NotebookClient
    nb = nbformat.read(NOTEBOOK, as_version=4)
    # Select the requested interpreter even if the user's default kernelspec points elsewhere.
    km = KernelManager(kernel_name="python3")
    km.kernel_spec.argv[0] = sys.executable
    guard = "import sys, importlib.util\nassert sys.executable == " + repr(sys.executable)
    if mode == "standalone":
        if require_absent:
            guard += "\nassert importlib.util.find_spec('combinatorial_opt') is None"
        else:
            guard += "\nsys.modules['combinatorial_opt'] = None"
    nb.cells.insert(0, nbformat.v4.new_code_cell(guard))
    start = time.perf_counter()
    runner = NotebookClient(nb, km=km, timeout=120)
    try:
        runner.execute()
    finally:
        if km.has_kernel:
            km.shutdown_kernel(now=True)
    nb.cells.pop(0)
    output = "\n".join(o.get("text", "") for c in nb.cells for o in c.get("outputs", []))
    assert ("Package cross-check passed" if mode == "project" else "Standalone notebook:") in output
    code = [c for c in nb.cells if c.cell_type == "code"]
    assert all(c.execution_count is not None and not any(o.output_type=="error" for o in c.outputs) for c in code)
    return dict(mode=mode, status="passed", execution="ipykernel via nbclient", code_cells=len(code),
                seconds=round(time.perf_counter()-start, 2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", choices=("project","standalone"), help=argparse.SUPPRESS)
    parser.add_argument("--write-outputs", action="store_true")
    parser.add_argument("--standalone-python", type=Path, help="separate notebook-capable interpreter without this package")
    parser.add_argument("--require-absent", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--kernel", action="store_true", help="also exercise actual kernel transport")
    args = parser.parse_args()
    if args.worker:
        record = kernel_worker(args.worker,args.require_absent) if args.kernel else worker(args.worker,args.write_outputs,args.require_absent)
        print(json.dumps(record))
        return
    records = []
    with tempfile.TemporaryDirectory(prefix="combinatorial_standalone_") as tmp:
        for kernel in ([False, True] if args.kernel else [False]):
            for mode,cwd in [("project",ROOT), ("standalone",Path(tmp))]:
                standalone = mode == "standalone" and args.standalone_python is not None
                python = args.standalone_python.absolute() if standalone else sys.executable
                command = [str(python), str(Path(__file__).resolve()), "--worker", mode]
                if standalone:
                    command.append("--require-absent")
                if kernel:
                    command.append("--kernel")
                elif args.write_outputs and mode == "project":
                    command.append("--write-outputs")
                result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=240)
                if result.returncode:
                    raise RuntimeError(f"{mode}\n{result.stdout}\n{result.stderr}")
                record = json.loads(result.stdout.strip().splitlines()[-1])
                records.append(record)
                print(json.dumps(record), flush=True)
    (ROOT/"benchmarks/notebook_validation.json").write_text(json.dumps(records, indent=2)+"\n")


if __name__ == "__main__":
    main()
