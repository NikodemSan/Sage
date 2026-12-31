"""Replay every game. Only compute the paired screen result for a complete run."""
from collections import Counter
import gzip
import json
from math import log10, sqrt
import random
from statistics import mean, stdev

import chess

from build import BOOK, HERE, CORES
from changes import NAMES
import run


def elo(p):
    return 400 * log10(p / (1-p))


def replay(fen, game, stats, base, inc):
    b = chess.Board(fen)
    clocks = [float(base), float(base)]
    votes = [0, 0]
    quiet = sign = 0
    reason, result = "limit", 0
    for ply, (move, us, cp, depth, nodes, fallback) in enumerate(game["log"], 1):
        side = game["white"] ^ int(b.turn == chess.BLACK)
        s = stats[side]
        s.update(calls=1, fallbacks=fallback, clock_us=us)
        if cp is not None and not fallback:
            s.update(scored=1, depth=depth, nodes=nodes, search_us=us)
        assert us > 0 and b.parse_uci(move) in b.legal_moves
        clocks[side] -= us/1000
        if clocks[side] < 0:
            reason, result = "time", 2*side-1
            s.update(flags=1)
            break
        clocks[side] += inc
        b.push_uci(move)
        if b.is_checkmate():
            reason, result = "mate", 1-2*side
            break
        if b.is_stalemate() or b.is_insufficient_material() or b.halfmove_clock >= 100 or b.is_repetition(3):
            reason = "rules"
            break
        if cp is None or fallback:
            continue
        score = cp if side == 0 else -cp
        direction = int(score >= 800) - int(score <= -800)
        if direction != sign:
            votes = [0, 0]
        sign = direction
        if sign:
            votes[side] += 1
        if min(votes) >= 5:
            reason, result = "win", sign
            break
        quiet = quiet+1 if b.fullmove_number >= 40 and abs(cp) <= 10 else 0
        if quiet >= 16:
            reason = "equal"
            break
    assert ply == len(game["log"]) <= 400
    assert reason != "limit" or ply == 400
    assert (reason, result) == (game["reason"], game["result"])
    assert [round(v, 3) for v in clocks] == game["clock"]
    return result



def read(folder, batches, inc):
    batches = list(batches)
    paths = [folder / f"b{k:02d}.json.gz" for k in range(len(batches))]
    if not all(path.is_file() for path in paths):
        raise SystemExit("Need every block before scoring.")
    points, results = [], []
    stats = [Counter(flags=0), Counter(flags=0)]
    reasons = Counter()
    for p, jobs in zip(paths, batches):
        rows = json.loads(gzip.decompress(p.read_bytes()))
        assert len(rows) == len(jobs)
        for r, job in zip(rows, jobs):
            assert all(r[key] == v for key, v in job.items()) and r["core"] in CORES
            assert [g["white"] for g in r["games"]] == [r["first"], 1-r["first"]]
            pair = [replay(r["fen"], g, stats, r["base"], inc) for g in r["games"]]
            reasons.update(g["reason"] for g in r["games"])
            results.extend(pair)
            assert r["score"] == sum(pair)/2
            points.append((1+r["score"])/2)
    for s in stats:
        s.update(mean_depth=s["depth"]/s["scored"], nps=s["nodes"]*1e6/s["search_us"])
    report = dict(pairs=len(points), wdl=[results.count(i) for i in (1, 0, -1)],
                  paired_counts=[points.count(i/4) for i in range(5)], reasons=reasons,
                  player0=stats[0], player1=stats[1])
    return points, report


def screen():
    batches = list(run.schedule())
    points, report = read(run.OUT, batches, run.INC)
    jobs = [j for batch in batches for j in batch]
    values = {name: [] for name in NAMES}
    for start in range(0, len(jobs), 16):
        signs = [[1 if j["masks"][0] & (2 << i) else -1 for j in jobs[start:start+16]]
                 for i in range(len(NAMES))]
        for j, (name, col) in enumerate(zip(NAMES, signs)):
            assert sum(col) == 0
            assert all(sum(a*b for a,b in zip(prev, col)) == 0 for prev in signs[:j])
            values[name].append(mean(v*(2*p-1) for v,p in zip(col, points[start:start+16])))
    factors = []
    for name, vals in values.items():
        delta, se = mean(vals), stdev(vals)/sqrt(len(vals))
        factors.append(dict(name=name, delta=delta, se=se, elo=elo((1+delta)/2),
                            interval=[elo((1+delta-1.96*se)/2),elo((1+delta+1.96*se)/2)]))
    factors.sort(key=lambda t: -t['delta'])
    keep = [v["name"] for v in factors if v["delta"] > 0.6*v["se"]][:7]
    mask = 1 + sum(2 << NAMES.index(k) for k in keep)
    report.update(factors=factors, keep=keep, mask=mask)
    for f in factors:
        print(f["name"], round(f["elo"],2), [round(v,1) for v in f['interval']])
    print("flags",report["reasons"].get("time",0),"keep",keep,mask)
    return report


def confirmation():
    import confirm
    points, report = read(confirm.OUT, confirm.schedule(), confirm.INC)
    p, se = mean(points), stdev(points)/sqrt(len(points))
    report.update(score=p,se=se,elo=elo(p),interval=[elo(p-1.96*se), elo(p+1.96*se)])
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    import sys
    mode = sys.argv[1]
    assert mode in ("screen", "confirm")
    result = screen() if mode == "screen" else confirmation()
    (HERE/mode/"result.json").write_text(json.dumps(result,indent=2)+"\n",newline="\n")
