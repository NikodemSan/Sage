"""Score fastchess PGNs: wins, draws, losses, complete-pair counts and Elo with a paired 95% range.

  python score.py GAMES.pgn[.gz] ...      the side that is not the baseline is the one scored
"""
import gzip
import json
import math
from pathlib import Path
import re
import sys


# Older players first. The earlier one in a match is its baseline.
ORDER = ["base", "pawnfast", "n5", "dev", "c-fall", "hunter-g24p4-151226-leaf0-s8192", "apexL", "hunterL", "hunter3", "hunter3t", "h3t", "h4"]


def age(name):
    return ORDER.index(name) if name in ORDER else len(ORDER)


def elo(p):
    return round(-400 * math.log10(1 / min(max(p, 1e-6), 1 - 1e-6) - 1), 1)


def score(path):
    text = (gzip.open if str(path).endswith(".gz") else open)(path, "rt", errors="ignore").read()
    games, pairs, first, other, odd = [], {}, None, None, {}
    for block in re.split(r"\n(?=\[Event )", text):
        tag = dict(re.findall(r'^\[(\w+) "(.*?)"\]', block, re.M))
        if "White" not in tag:
            continue
        if first is None:
            other, first = sorted((tag["White"], tag["Black"]), key=age)
        end = tag.get("Termination", "normal")
        if tag["Result"] == "*":
            continue  # still playing when the match was stopped
        if end not in ("normal", "adjudication"):
            odd[end] = odd.get(end, 0) + 1
        white = {"1-0": 1.0, "0-1": 0.0}.get(tag["Result"], 0.5)
        s = white if tag["White"] == first else 1 - white
        games.append(s)
        pairs.setdefault(tag["Round"].split(".")[0], []).append(s)
    both = [sum(p) / 2 for p in pairs.values() if len(p) == 2]
    n, mean = len(both), sum(both) / len(both)
    half = 1.96 * math.sqrt(sum((x - mean) ** 2 for x in both) / n / n)
    return dict(player=first, against=other, games=len(games), win=games.count(1.0), draw=games.count(0.5), loss=games.count(0.0),
                pairs=[sum(x == k / 4 for x in both) for k in range(5)], elo=elo(mean),
                range95=[elo(mean - half), elo(mean + half)], abnormal=odd)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        p = Path(name)
        label = p.parent.name if p.name == "games.pgn" else p.name.split(".pgn")[0]
        print(json.dumps({"match": label, **score(p)}))
