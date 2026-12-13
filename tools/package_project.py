"""Create the course ZIP from the repository's distribution files."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = (
    "README.md","IMPROVEMENT_REPORT.md","VALIDATION.md","LICENSE","pyproject.toml",
    ".gitignore",".gitattributes",".github/workflows/tests.yml",
    "Build_Combinatorial_Opt_Step_by_Step.ipynb","Combinatorial_Opt_Demo.html",
    "combinatorial_opt/*.py","combinatorial_opt/comparisons.json","combinatorial_opt/web/index.html",
    "configs/*.json","tests/test_*.py","tools/*.py","examples/*.json","examples/*.tsp",
    "examples/public/README.md","examples/public/LICENSE-Apache-2.0.txt","examples/public/ft06*.json",
    "benchmarks/*.json","benchmarks/*.csv","benchmarks/study/*.json","benchmarks/study/*.csv",
    "benchmarks/long/manifest.json","benchmarks/long/paired.csv","benchmarks/long/results.json.gz",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=ROOT/"combinatorial-opt-lab.zip")
    parser.add_argument("--verify-extracted", action="store_true", help="check the extracted project with site packages disabled")
    args = parser.parse_args()
    files = set()
    for pattern in PATTERNS:
        found = [p for p in ROOT.glob(pattern) if p.is_file() and not p.is_symlink()]
        if not found:
            raise ValueError(f"missing distribution input: {pattern}")
        files.update(found)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        archive = Path(tmp)/"project.zip"
        with ZipFile(archive,"w",compression=ZIP_DEFLATED,compresslevel=9) as z:
            for path in sorted(files):
                z.write(path,Path("combinatorial-opt")/path.relative_to(ROOT))
        with ZipFile(archive) as z:
            assert z.testzip() is None and len(z.namelist()) == len(files)
            if args.verify_extracted:
                z.extractall(tmp)
        if args.verify_extracted:
            project = Path(tmp)/"combinatorial-opt"
            commands = [
                ["tools/build_notebook.py", "--check"],
                ["-m", "combinatorial_opt", "demo", "--budget", "40", "--out", str(Path(tmp)/"demo")],
                ["-m", "combinatorial_opt", "report", "benchmarks/long/results.json.gz", "--out", str(Path(tmp)/"long.html")],
            ]
            for bundle in ["results.json","scaling.json","study/results.json","long/results.json.gz"]:
                commands.append(["tools/verify_replay.py", "benchmarks/"+bundle])
            for command in commands:
                subprocess.run([sys.executable,"-E","-S",*command], cwd=project, check=True, timeout=90)
        archive.replace(args.out)
    print(f"{len(files)} files, {args.out.stat().st_size} bytes, SHA-256 {hashlib.sha256(args.out.read_bytes()).hexdigest()}")
    print(args.out.resolve())


if __name__=="__main__":
    main()
