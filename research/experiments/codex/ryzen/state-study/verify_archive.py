"""Check the published traces offline. --full also reconstructs the pinned engines."""
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

root = Path(__file__).resolve().parent
blind = root / "net4-state-blind"
match = root / "net4-scale812-match"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(folder, *args):
    subprocess.run([sys.executable, "-B", *args], cwd=folder, check=True)


def restore(base):
    commit = json.loads((blind / "plan.json").read_bytes())["source"]["sage_epyc"]
    tree = subprocess.check_output(["git", "archive", "--format=zip", commit, "sage_epyc"],
                                   cwd=root.parents[4])
    models = {"control": "epoch4/training/fast/run/epoch-4.npz",
              "scale812": "scale812/fast/run-4/epoch-4.npz"}
    files = json.loads((match / "evidence/plan.json").read_bytes())["files"]
    with ZipFile(BytesIO(tree)) as archive:
        for arm, manifest in files.items():
            for name, digest in manifest.items():
                dest = base / match.name / "engines" / arm / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                data = ((root.parent / models[arm]).read_bytes() if name == "weights.npz"
                        else archive.read("sage_epyc/" + name))
                assert sha(data) == digest, (arm, name)
                dest.write_bytes(data)
    shutil.copytree(base / match.name / "engines/scale812", base / blind.name / "engine")


def full():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for folder in [blind, match]:
            shutil.copytree(folder, base / folder.name, ignore=shutil.ignore_patterns("__pycache__"))
        restore(base)
        run(base / match.name, "recount.py")
        diagnosis = base / match.name / "diagnosis"
        orig = json.loads((diagnosis / "decisions.json").read_bytes())
        run(diagnosis, "summarize.py")
        assert orig == json.loads((diagnosis / "decisions.json").read_bytes())
        run(diagnosis, "check_report.py")
        run(base / blind.name, "grade.py", "check")
        if os.environ.get("SF18"):
            run(base / blind.name, "analyze.py")
        else:
            print("Skipped analyze.py because SF18 was unset.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Verification requires Python assertions")
    for folder in [root, blind, match / "diagnosis"]:
        manifest = (folder / "SHA256SUMS").read_text().splitlines()
        for line in manifest:
            expected, name = line.split("  ", 1)
            assert sha((folder / name).read_bytes()) == expected, name
        print(folder.name, len(manifest), "hashes verified", flush=True)
    run(root, "review.py")
    run(blind, "recount.py")
    if "--full" in sys.argv:
        full()
