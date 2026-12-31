"""Verify the published candidate and matches without importing a chess engine."""
import gzip
import hashlib
import io
import json
import zipfile
from collections import defaultdict

from build import HERE
from run import summary

EXPECTED = "ab43c5bb9e1c3e94f8fd36c6040bccd0750b05887baead6036d5a6ec0a31a22c"


def verify_package():
    root = HERE / "candidate"
    payload = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    pins = json.loads(payload["provenance.json"])["file_sha256"]
    assert set(payload) == set(pins) | {"provenance.json"} and len(payload) == 82
    for name, digest in pins.items():
        assert hashlib.sha256(payload[name]).hexdigest() == digest, name
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(zipfile.ZipInfo(name, (2026, 12, 31, 0, 0, 0)), data)
    assert hashlib.sha256(buf.getvalue()).hexdigest() == EXPECTED
    print("Candidate matches the tested fixed package", EXPECTED)


def verify_games():
    initial = json.loads((HERE / "games/manifest.json").read_bytes())
    joint = json.loads((HERE / "joint/manifest.json").read_bytes())
    for filename in ("build.py", "game.py", "run.py", "panel.json"):
        assert hashlib.sha256((HERE / filename).read_bytes()).hexdigest() == initial["hashes"][filename]
    for key, filename in (("prior", "games/manifest.json"), ("driver", "joint.py"), ("audit", "audit.py")):
        assert hashlib.sha256((HERE / filename).read_bytes()).hexdigest() == joint[key]
    book = json.loads((HERE / "panel.json").read_bytes())
    counts = {"games": {"spsa": 1200, "fraction": 300, "conflict": 300, "tuned": 600},
              "joint": {"stock": 300, "fraction": 300}}
    for folder, expected in counts.items():
        matches = defaultdict(dict)
        for i in range(70 if folder == "games" else 20):
            raw = (HERE / folder / f"block{i:02d}.json.gz").read_bytes()
            for row in json.loads(gzip.decompress(raw)):
                name, idx = row["test"], row["i"]
                assert idx not in matches[name]
                panel = "confirm" if folder == "joint" else "tune" if name == "spsa" else "screen"
                assert row["fen"] == book[panel][idx + (300 if name == "tuned" else 0)]["fen"]
                games = row["games"]
                assert sorted(g["white"] for g in games) == [0, 1]
                assert all(g["log"] and g["result"] in (-1, 0, 1) for g in games)
                assert sum(g["result"] for g in games) == 2 * row["score"]
                matches[name][idx] = dict(score=row["score"], games=[dict(result=g["result"]) for g in games])
        assert set(matches) == set(expected)
        for name, n in expected.items():
            assert set(matches[name]) == set(range(n))
            print(folder, name, 2*n, "games", "fit only" if name == "spsa" else summary(list(matches[name].values())))


if __name__ == "__main__":
    verify_package()
    verify_games()
