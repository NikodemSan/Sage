"""Fixed follow-up. Compare the combination against stock and the strongest single estimate."""
import gzip
import json
import multiprocessing as mp
import random
import time
from concurrent.futures import ProcessPoolExecutor
from statistics import mean
from audit import classify
from build import BASE, HERE, fingerprints, sha
from game import init, pair
from run import BOOK, CORES, OUT, job, summary, update

FOLDER = HERE / "joint"
ACTIVE = [18, 41, 40, 28, 75, 59, 141, 134, 163, 2, 1]
SEED = 31122658
BASE_MS, INCREMENT = 5000, 25


def check_fit():
    manifest = json.loads((OUT / "manifest.json").read_bytes())
    assert all(manifest["hashes"][k] == v for k, v in fingerprints().items())
    for p in (BOOK, HERE / "run.py", HERE / "game.py", HERE / "build.py"):
        assert sha(p) == manifest["hashes"][p.name]
    tail = []
    theta = BASE[:9]
    for k in range(50):
        theta = update(theta, json.loads(gzip.decompress((OUT / f"block{k:02d}.json.gz").read_bytes())))
        if k >= 25:
            tail.append(theta)
    assert ACTIVE[:9] == [round(mean(col)) for col in zip(*tail)]


def run():
    check_fit()
    FOLDER.mkdir(exist_ok=True)
    path = FOLDER / "manifest.json"
    record = dict(prior=sha(OUT / "manifest.json"), driver=sha(HERE / "joint.py"), audit=sha(HERE / "audit.py"),
                  seed=SEED, candidate=ACTIVE, clock=[BASE_MS, INCREMENT])
    if path.exists():
        assert json.loads(path.read_bytes()) == record
    else:
        path.write_text(json.dumps(record, indent=2) + "\n")
    book = json.loads(BOOK.read_bytes())["confirm"]
    cores = mp.Queue()
    for c in CORES:
        cores.put(c)
    barrier = mp.Barrier(len(CORES))
    stats = {"stock": [], "fraction": []}
    clean = {key: [] for key in stats}
    t = time.monotonic()
    with ProcessPoolExecutor(len(CORES), initializer=init, initargs=(cores, barrier, INCREMENT)) as pool:
        for k in range(20):
            rng = random.Random(SEED + k)
            tasks = []
            for i in range(15*k, 15*k + 15):
                for name, right in (("stock", BASE), ("fraction", BASE[:9] + [0, 1])):
                    task = job(name, i, book[i], ACTIVE, right, rng)
                    task["base"] = BASE_MS
                    tasks.append(task)
            rng.shuffle(tasks)
            path = FOLDER / f"block{k:02d}.json.gz"
            if path.exists():
                rows = json.loads(gzip.decompress(path.read_bytes()))
            else:
                if (HERE / "STOP").exists():
                    break
                rows = list(pool.map(pair, tasks))
                tmp = path.with_suffix(".tmp")
                tmp.write_bytes(gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), compresslevel=4, mtime=0))
                tmp.replace(path)
            assert len(rows) == len(tasks)
            for row, task in zip(rows, tasks):
                assert all(row[key] == value for key, value in task.items())
                name = row["test"]
                item = dict(score=row["score"], games=[dict(result=g["result"]) for g in row["games"]])
                stats[name].append(item)
                flags = [classify(row, g) for g in row["games"] if g["reason"] == "time"]
                if flags:
                    print("clock", flags, flush=True)
                    if not all(f["table"] for f in flags):
                        raise RuntimeError("Inspect non-tablebase timeout")
                else:
                    clean[name].append(item)
            if k == 0 or k % 5 == 4:
                print(k + 1, "blocks", round(time.monotonic() - t), "seconds", {n: summary(a) for n, a in stats.items()}, flush=True)
    for n, a in clean.items():
        if len(a) != len(stats[n]):
            print(n, "no flagged pairs", summary(a))


if __name__ == "__main__":
    run()
