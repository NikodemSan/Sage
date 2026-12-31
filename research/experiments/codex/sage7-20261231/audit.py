"""Attribute flags by replay and quantify their influence on paired results."""
import gzip
import json
from collections import defaultdict
import chess
from run import OUT, summary


def classify(row, g):
    b = chess.Board(row["fen"])
    for m in g["log"][:-1]:
        b.push_uci(m[0])
    move, us, cp, depth, nodes, fallback = g["log"][-1]
    b.parse_uci(move)
    table = (len(b.piece_map()) <= 4 and not b.castling_rights and b.legal_moves.count() > 1
             and not fallback and cp is None and depth == nodes == 0 and us / 1000 + min(g["clock"]) >= 100)
    return dict(test=row["test"], pair=row["i"], white=g["white"], flag=(g["result"]+1)//2,
                table=table, fen=b.fen(), us=us, result=g["result"])


def audit():
    clean = defaultdict(list)
    flagged = defaultdict(list)
    for path in sorted(OUT.glob("block*.json.gz")):
        for row in json.loads(gzip.decompress(path.read_bytes())):
            name = row["test"]
            flags = [classify(row, g) for g in row["games"] if g["reason"] == "time"]
            if flags:
                flagged[name].extend(flags)
            elif name != "spsa":
                clean[name].append(dict(score=row["score"], games=[dict(result=g["result"]) for g in row["games"]]))
    for name, rows in flagged.items():
        for item in rows:
            print(json.dumps(item))
        if clean[name]:
            print("Omitting both games of each flagged pair", name, summary(clean[name]))


if __name__ == "__main__":
    audit()
