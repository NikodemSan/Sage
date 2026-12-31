"""Run paired SPSA and two interleaved screens. Restart by replaying complete blocks."""
import gzip
import json
import math
import multiprocessing as mp
import random
import statistics
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from build import BASE, HERE, PIN, BUILD, fingerprints, sha
from game import init, pair

OUT = HERE / "games"
CORES = [0, 2, 4, 6, 8, 10]
BOOK = HERE / "panel.json"
SEED = 31122607
MS, INC = 3000, 25
# minimum, maximum, final perturbation. Stable factors, base and multiplier in percent.
SPEC = [(5, 80, 10), (5, 75, 8), (5, 80, 12), (8, 110, 14),
        (20, 95, 12), (15, 80, 10), (110, 200, 14), (80, 210, 24), (30, 220, 34)]


def clip(i, v):
    lo, hi, _ = SPEC[i]
    return min(hi, max(lo, v))


def job(name, i, row, left, right, rng, **attrs):
    return dict(test=name, i=i, fen=row["fen"], knobs=[left, right], first=rng.randrange(2), base=MS, **attrs)


def jobs(block, book, theta, tail):
    rng = random.Random(SEED + block)
    tasks = []
    if block < 50:
        for j in range(24):
            i = block * 24 + j
            c = (1200 / (1 + i)) ** .101
            signs = [rng.choice([-1, 1]) for _ in SPEC]
            arms = [[round(clip(k, t + side * c * signs[k] * SPEC[k][2])) for k, t in enumerate(theta)] + [0, 0] for side in (1, -1)]
            tasks.append(job("spsa", i, book["tune"][i], *arms, rng, signs=signs))
        for j in range(6):
            i = block * 6 + j
            row = book["screen"][i]
            tasks.append(job("conflict", i, row, BASE[:9] + [2, 0], BASE, rng))
            tasks.append(job("fraction", i, row, BASE[:9] + [0, 1], BASE, rng))
    else:
        winner = [round(statistics.mean(p)) for p in zip(*tail)] + [0, 0]
        for j in range(30):
            i = (block - 50) * 30 + j
            tasks.append(job("tuned", i, book["screen"][300+i], winner, BASE, rng))
    rng.shuffle(tasks)
    return tasks


def update(theta, rows):
    delta = [0.] * len(SPEC)
    for r in rows:
        if r["test"] == "spsa":
            k = r["i"] + 1
            gain = .060 * (1320 / (120 + k)) ** .602 / (1200 / k) ** .101
            for i, direction in enumerate(r["signs"]):
                delta[i] += gain * SPEC[i][2] * r["score"] * direction
    return [clip(i, t + d) for i, (t, d) in enumerate(zip(theta, delta))]


def summary(rows):
    counts = Counter(g["result"] for r in rows for g in r["games"])
    x = [r["score"] for r in rows]
    mean = statistics.mean(x)
    half = 1.96 * statistics.stdev(x) / math.sqrt(len(x)) if len(x) > 1 else 2
    def elo(v):
        v = max(-.9999, min(.9999, v))
        return round(400 * math.log10((1 + v) / (1 - v)), 1)
    return dict(wdl=[counts[i] for i in (1, 0, -1)], elo=elo(mean), ci=[elo(mean-half), elo(mean+half)])


def main():
    files = fingerprints()
    assert files == json.loads((BUILD / "verified.json").read_text())
    files.update({p.name: sha(p) for p in [BOOK, HERE / "run.py", HERE / "game.py", HERE / "build.py"]})
    manifest = dict(pin=PIN, hashes=files, cores=CORES, clock=[MS, INC], seed=SEED)
    OUT.mkdir(exist_ok=True)
    record = OUT / "manifest.json"
    if record.exists():
        assert json.loads(record.read_text()) == manifest
    else:
        record.write_text(json.dumps(manifest, indent=2) + "\n")
    book = json.loads(BOOK.read_bytes())
    theta = BASE[:9]
    tail = []
    stats = defaultdict(list)
    cores = mp.Queue()
    for cpu in CORES:
        cores.put(cpu)
    barrier = mp.Barrier(len(CORES))
    t = time.monotonic()
    played = 0
    with ProcessPoolExecutor(len(CORES), initializer=init, initargs=(cores, barrier, INC)) as pool:
        for k in range(70):
            path = OUT / f"block{k:02d}.json.gz"
            tasks = jobs(k, book, theta, tail)
            fresh = not path.exists()
            if fresh:
                if (HERE / "STOP").exists():
                    break
                rows = []
                for row in pool.map(pair, tasks):
                    rows.append(row)
                    if played == 0 and len(rows) == 1:
                        print("First pair", row["test"], [(g["reason"], len(g["log"])) for g in row["games"]], flush=True)
                tmp = path.with_suffix(".tmp")
                tmp.write_bytes(gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), compresslevel=4, mtime=0))
                tmp.replace(path)
                played += len(rows) * 2
            else:
                rows = json.loads(gzip.decompress(path.read_bytes()))
            assert len(rows) == len(tasks)
            for row, task in zip(rows, tasks):
                assert all(row[a] == v for a, v in task.items())
                stats[row["test"]].append(dict(score=row["score"], games=[dict(result=g["result"], reason=g["reason"]) for g in row["games"]]))
            if k < 50:
                theta = update(theta, rows)
                if k >= 25:
                    tail.append(theta)
            times = sum(g["reason"] == "time" for a in stats.values() for r in a for g in r["games"])
            if times > 3:
                raise ValueError("Inspect time losses before continuing")
            if fresh and (k == 0 or k % 5 == 4):
                print(k+1, "blocks", played, "new games", round(time.monotonic()-t), "seconds", times, "flags",
                      [round(v) for v in theta], {n: summary(a) for n, a in stats.items() if n != "spsa"}, flush=True)
            if k == 49:
                print("Frozen parameters", [round(statistics.mean(v)) for v in zip(*tail)], flush=True)


if __name__ == "__main__":
    main()
