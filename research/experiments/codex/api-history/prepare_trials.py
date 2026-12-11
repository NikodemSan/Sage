"""Export the pinned and candidate engines and reuse the published timing harness."""
import argparse
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile

BASE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
HARNESS = "12b143725a8b1acacd49faffd251a9a90bae7a26"
CONTROLLER = "research/experiments/codex/terminal-scoring/optimization/paired_timing.py"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    root = args.scratch
    root.mkdir(parents=True)
    archive = subprocess.check_output(["git", "archive", "--format=zip", BASE, "sage_epyc"])
    with ZipFile(BytesIO(archive)) as package:
        for name in package.namelist():
            rel = Path(name)
            assert rel.parts[0] == "sage_epyc" and not rel.is_absolute() and ".." not in rel.parts
            dest = root / "base" / rel
            if not name.endswith("/"):
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(package.read(name))
    # Include the network and tablebases from the pinned archive.
    candidate = root / "candidate" / "sage_epyc"
    shutil.copytree(root / "base" / "sage_epyc", candidate)
    for name in ("agent.py", "zengine.py"):
        shutil.copyfile(Path("sage_epyc") / name, candidate / name)
    bench = subprocess.check_output(["git", "show", HARNESS + ":testing/terminal_scoring.py"]).decode()
    needle = "    emit(mode=args.mode, baseline=BASELINE, weights_sha256=digest,"
    assert bench.count(needle) == 1
    bench = bench.replace(needle, needle + '''
         history_source_sha256={name: hashlib.sha256((directory / name).read_bytes().replace(b"\\r\\n", b"\\n")).hexdigest()
                                for name in ("agent.py", "zengine.py")},''')
    (root / "bench.py").write_text(bench, encoding="utf-8", newline="\n")
    paired = subprocess.check_output(["git", "show", HARNESS + ":" + CONTROLLER]).decode()
    needle = 'Path(__file__).resolve().parents[5] / "testing" / "terminal_scoring.py"'
    assert paired.count(needle) == 1
    paired = paired.replace(needle, 'Path(__file__).resolve().with_name("bench.py")')
    (root / "paired_timing.py").write_text(paired, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
