"""Build wheel through sdist, then exercise its installed CLI and loopback API in a clean venv."""
import argparse
import csv
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen
import venv
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, default=ROOT/"benchmarks/package_validation.json")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="co_release_") as tmp:
        work = Path(tmp)
        def run(argv):
            result = subprocess.run(list(map(str,argv)),cwd=work,capture_output=True,text=True,timeout=120)
            if result.returncode:
                raise RuntimeError(f"{argv}\n{result.stdout}\n{result.stderr}")
            return result.stdout
        run([sys.executable,"-m","build","--no-isolation","--outdir",work/"dist",ROOT])
        wheel, = (work/"dist").glob("*.whl")
        with zipfile.ZipFile(wheel) as z:
            assert {"combinatorial_opt/web/index.html","combinatorial_opt/comparisons.json"} <= set(z.namelist())
            assert not any(n.startswith(("outputs/","benchmarks/","examples/")) for n in z.namelist())
        env = work/"core"
        venv.EnvBuilder(with_pip=True).create(env)
        scripts = env/("Scripts" if sys.platform=="win32" else "bin")
        python = scripts/("python.exe" if sys.platform=="win32" else "python")
        cli = scripts/("combinatorial-opt.exe" if sys.platform=="win32" else "combinatorial-opt")
        run([python,"-m","pip","install","--no-index","--no-deps",wheel])
        run([python,"-I","-c","import combinatorial_opt, importlib.util, sys; from pathlib import Path; "
             "assert Path(combinatorial_opt.__file__).is_relative_to(sys.prefix); "
             "assert all(importlib.util.find_spec(p) is None for p in ('ortools','pytest','IPython'))"])
        run([cli,"demo","--budget","40","--out","demo"])
        run([cli,"benchmark","--instance",ROOT/"examples/synthetic_euc2d.tsp","--seeds","0,1",
             "--budget","30","--out","tsplib"])
        run([cli,"benchmark","--problem","knapsack","--size","30","--structure","correlated","--capacity-fraction",".18",
             "--instance-seeds","101,203","--seeds","0,1","--algorithms","greedy,simulated_annealing","--budget","60",
             "--parameters",json.dumps({"simulated_annealing":{"neighborhood":"feasible","repair_rule":"none"}}),"--out","structured"])
        run([cli,"benchmark","--instance",ROOT/"examples/public/ft06.json","--algorithms","job_order","--target","55","--out","public"])
        run([cli,"report","structured/results.json","--out","custom.html"])
        for directory,count in [("demo",3),("tsplib",1),("structured",2),("public",1)]:
            cases = json.loads((work/directory/"results.json").read_text())["cases"]
            assert len(cases) == count
            with (work/directory/"runs.csv").open() as table:
                assert len(list(csv.DictReader(table))) == sum(len(c["runs"]) for c in cases)
            assert 'id="experiment-data"' in (work/directory/"dashboard.html").read_text()
        assert json.loads((work/"tsplib/results.json").read_text())["cases"][0]["reference"]["value"] == 40
        assert json.loads((work/"public/results.json").read_text())["cases"][0]["reference"]["kind"] == "lower_bound"
        server = subprocess.Popen([cli,"serve","--results","structured/results.json","--port","0"],cwd=work,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        try:
            first_line = server.stdout.readline()
            address = re.search(r"http://127\.0\.0\.1:\d+", first_line)
            if address is None:
                raise RuntimeError("installed server failed to start: "+first_line+server.stdout.read())
            url = address.group()
            assert json.load(urlopen(url+"/api/health",timeout=10))["status"]=="ok"
            assert "LOCAL EXPERIMENT APP" in urlopen(url,timeout=10).read().decode()
            payload = dict(kind="jobshop",size=4,structure="bottleneck",comparison="controlled",budget=60,seeds=[0,1])
            request = Request(url+"/api/run",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","Origin":url})
            result = json.load(urlopen(request,timeout=15))
            assert any(r["algorithm"]=="sa_critical" and r["diagnostics"]["guidance_decodes"]>0 for r in result["runs"])
        finally:
            server.terminate()
            server.wait(timeout=10)
        record = dict(status="passed", python=sys.version.split()[0], build=importlib.metadata.version("build"), wheel=wheel.name,
                      wheel_from_sdist=True, clean_runtime_dependencies=[], packaged_assets=["web/index.html","comparisons.json"],
                      cli=["demo","benchmark TSPLIB","benchmark structured + parameters","benchmark public JSON","report","serve"],
                      http=["GET /","GET /api/health","POST /api/run controlled"])
        args.record.write_text(json.dumps(record,indent=2)+"\n")
        print(json.dumps(record))


if __name__=="__main__":
    main()
