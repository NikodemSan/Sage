"""Summarise completed pairs and audit clock comparability without running a player."""
import gzip
import json
from collections import Counter, defaultdict
from statistics import mean
from run import OUT, summary, BASE, update, MS, INC


def report():
    scores = defaultdict(list)
    usage = defaultdict(Counter)
    theta, tail = BASE[:9], []
    paths = sorted(OUT.glob("block*.json.gz"))
    for block, path in enumerate(paths):
        assert path.name == f"block{block:02d}.json.gz"
        rows = json.loads(gzip.decompress(path.read_bytes()))
        if block < 50:
            theta = update(theta, rows)
            if block >= 25:
                tail.append(theta)
        for row in rows:
            name = row["test"]
            assert {g["white"] for g in row["games"]} == {0, 1}
            assert row["score"] == sum(g["result"] for g in row["games"]) / 2
            scores[name].append(dict(score=row["score"], games=[dict(result=g["result"]) for g in row["games"]]))
            for g in row["games"]:
                clock = [MS * 1000, MS * 1000]
                for j, (move, us, cp, depth, nodes, fallback) in enumerate(g["log"]):
                    who = g["white"] ^ (j % 2)
                    c = usage[name, who]
                    c["moves"] += 1
                    c["us"] += us
                    c["nodes"] += nodes
                    c["fallback"] += fallback
                    c["under100"] += clock[who] < 100000
                    if depth:
                        c["depth"] += depth
                        c["searches"] += 1
                    clock[who] -= us
                    if clock[who] >= 0:
                        clock[who] += INC * 1000
                    else:
                        assert g["reason"] == "time" and j == len(g["log"]) - 1
                        c["flag"] += 1
                assert all(abs(clock[p] / 1000 - g["clock"][p]) < .002 for p in range(2))
    print(len(paths), "blocks", 2 * sum(map(len, scores.values())), "games")
    if len(paths) >= 50:
        print("frozen", [round(mean(p)) for p in zip(*tail)])
    for name, rows in scores.items():
        print(name, len(rows), "pairs", summary(rows) if name != "spsa" else "fit only")
        for who in range(2):
            c = usage[name, who]
            print("  player", who, "mean depth", round(c["depth"] / max(c["searches"], 1), 2),
                  "ms/move", round(.001*c["us"]/c["moves"], 1), "moves", c["moves"],
                  "under100", c["under100"], "fallback", c["fallback"], "flags", c["flag"])


if __name__ == "__main__":
    report()
