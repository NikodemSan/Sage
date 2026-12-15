"""Check the public records offline with Python 3.10+ from a checkout."""
from pathlib import Path
import hashlib
import json
import math
import statistics

root = Path(__file__).resolve().parent


def read(path):
    return json.loads((root / path).read_bytes())


def sha(path):
    return hashlib.sha256((root / path).read_bytes()).hexdigest()


if not __debug__:
    raise RuntimeError("Use normal Python with assertions enabled.")
for line in (root / "SHA256SUMS").read_text().splitlines():
    digest, filename = line.split("  ", 1)
    assert sha(filename) == digest, filename
for base in (Path("."), Path("fast")):
    for name, digest in read(base / "ready.json")["files"].items():
        if name not in ("weights.npz", "thin.exe"):
            assert sha(base / name) == digest, name
assert read("fast/ready.json")["parent"] == sha("ready.json")
manifest = read("data/manifest.json")
original = read("../epoch4/training/data/manifest.json")
assert manifest["validation"] == original["validation"]
assert len(manifest["train"]) == 288
records = {r["file"]: r for r in manifest["train"]}
assert len(records) == 288 and all(records[r["file"]] == r for r in original["train"])
assert sum(r["count"] for r in records.values()) == manifest["positions"] == 811597824
assert read("audit.json")["manifest"] == sha("data/manifest.json")
rows = read("test.json")
assert len(rows) == 837 and sha("test.json") == sha("../epoch4/training/test.json")
ref = "../epoch4/training/fast/run/epoch-4.npz"
paths = {"reference": ref, "one": "fast/run-1/epoch-1.npz", "four": "fast/run-4/epoch-4.npz"}
for ep in (1, 4):
    run = Path(f"fast/run-{ep}")
    v, s = read(run / "verified.json"), read(run / "status.json")
    assert s["state"] == "complete" and v["steps"] == s["step"] == ep * 49536
    assert s["lock"] == v["lock"] == sha("fast/ready.json") + f"-epochs-{ep}"
    assert len(v["exports"]) == ep and v["log"] == sha(run / "training.log")
    for name, digest in v["exports"].items():
        assert sha(run / name) == digest, name
    if ep == 1:
        first = v["scores"]
    else:
        assert all(v["scores"][k] == item for k, item in first.items())
for name, path in paths.items():
    item = v["scores"][name]
    assert sha(path) == item["sha256"] and len(item["per_row"]) == item["exact"] == 837
    mae = statistics.mean(abs(y - row["cp"]) for y, row in zip(item["per_row"], rows))
    assert math.isclose(mae, item["mae"])
    print(name, round(mae, 4), "cp", sha(path))
