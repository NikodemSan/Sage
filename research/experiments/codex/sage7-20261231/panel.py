"""Recover a reusable panel from archived TWIC opening audits, keeping level positions for evaluation."""
import json
import random
import sys
from pathlib import Path
import chess
from build import HERE, ROOT, sha

rng = random.Random(311226)
level = ROOT / "research/experiments/claude/sage6-20261231/tools/level.epd"
def key(fen):
    return " ".join(fen.split()[:4])

reserved = {key(fen) for fen in level.read_text().splitlines() if fen.strip()}
pool = {}
sources = {}
for path in sorted(Path(sys.argv[1]).glob("net4-product-*/opening-audit.json")):
    for row in json.loads(path.read_bytes())["audit"]:
        cp = row.get("cp")
        if not isinstance(cp, int) or abs(cp) > 120:
            continue
        fen = row["fen"]
        k = key(fen)
        if k in reserved or k in pool:
            continue
        board = chess.Board(fen)
        if board.is_valid() and not board.is_game_over():
            name = path.parent.name
            if name not in sources:
                sources[name] = sha(path)
            pool[k] = dict(fen=fen, cp=cp, source=name, game=row["game"], issue=row.get("issue"))

rows = list(pool.values())
rng.shuffle(rows)
flat = [row for row in rows if abs(row["cp"]) <= 40]
sharp = [row for row in rows if abs(row["cp"]) > 40]
print("Level", len(flat), "others", len(sharp))
assert len(flat) >= 1500 and len(rows) >= 2700
train = (sharp + flat[1500:])[:1200]
rng.shuffle(train)
with (HERE / "panel.json").open("x", newline="\n") as out:
    json.dump(dict(sources=sources, tune=train, screen=flat[:900], confirm=flat[900:1500]), out, separators=(",", ":"))
    out.write("\n")
