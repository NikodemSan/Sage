"""Measure complete depth-14 searches on the existing diagnostic split after play."""
import json
from math import sqrt
import random
from time import perf_counter_ns

import build
import match

OUT = build.HERE / "depth.json"
SEED = 31122642


def ratio(rows, key):
    # Paired ratio of totals. Use one influence value per position.
    a = [row["learned"][key] for row in rows]
    b = [row["stock"][key] for row in rows]
    r = sum(a)/sum(b)
    k = len(rows)
    se = sqrt(k/(k-1)*sum((u-r*v)**2 for u, v in zip(a, b)))/sum(b)
    return dict(learned=sum(a), stock=sum(b), ratio=r, interval=[r-1.96*se, r+1.96*se])


def search(engine, fen, policy):
    engine.new_game()
    engine.last_fen = ""
    engine.sinfo[:] = 0
    engine._storage["policy"][0] = policy
    t = perf_counter_ns()
    move, score, depth = engine.search(fen, 1000000, 1000000, max_depth=14, allow_rescue=False)
    ns = perf_counter_ns() - t
    assert not engine.last_info["stats"]["stop"]
    assert int(engine._storage["policy"][0]) == policy
    return dict(move=move, score=int(score), depth=int(depth), nodes=int(engine.sinfo[0]), ns=ns)


def main():
    if OUT.exists():
        raise SystemExit("Retain the original run. Use a fresh checkout without depth.json.")
    match.generate()
    manifest = json.loads((match.OUT / "manifest.json").read_bytes())
    assert build.sha(build.BUILD / "zsearch.py") == manifest["hashes"]["zsearch.py"]
    build.activate(0)
    start = perf_counter_ns()
    import agent
    cold = (perf_counter_ns()-start)/1e9
    build.verify(agent)
    positions = json.loads(build.BOOK.read_bytes())["tune"][960:1200]
    order = [0, 1]*120
    random.Random(SEED).shuffle(order)
    rows = []
    for i, (position, first) in enumerate(zip(positions, order, strict=True), 960):
        row = dict(i=i, first=first)
        for active in (first, 1-first):
            row["learned" if active else "stock"] = search(agent.ENGINE, position["fen"], active)
        rows.append(row)
    summary = dict(cold_s=cold, seed=SEED, positions=len(rows),
                   changed_moves=sum(r["stock"]["move"] != r["learned"]["move"] for r in rows),
                   same_depth=sum(r["stock"]["depth"] == r["learned"]["depth"] for r in rows),
                   nodes=ratio(rows, "nodes"), ns=ratio(rows, "ns"))
    print(json.dumps(summary, indent=2))
    OUT.write_text(json.dumps(dict(summary=summary, rows=rows), indent=2)+"\n", newline="\n")


if __name__ == "__main__":
    main()
