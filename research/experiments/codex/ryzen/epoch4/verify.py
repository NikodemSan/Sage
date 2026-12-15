"""Recount the archived screens using Python 3 and chess 1.11.2. No engine runs."""
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import random
from statistics import mean

import chess.pgn

ROOT = Path(__file__).resolve().parent
CANDIDATE = "e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def replay(lane, specs, plan):
    verification = read(lane / "verification.json")
    raw = gzip.decompress((lane / "match.jsonl.gz").read_bytes())
    assert sha(raw) == verification["hashes"]["match.jsonl"]
    pgn = lane / "match.pgn"
    assert sha(pgn.read_bytes()) == verification["hashes"]["match.pgn"]
    rows = map(json.loads, raw.splitlines())
    assert next(rows)["plan_sha256"] == sha((lane.parent / "plan.json").read_bytes())
    with pgn.open(encoding="utf-8") as stream:
        for spec, record in zip(specs, verification["games"], strict=True):
            assert all(record[key] == value for key, value in spec.items())
            game = chess.pgn.read_game(stream)
            assert game and not game.errors and game.board().fen() == spec["fen"]
            assert [game.headers[c] for c in ("White", "Black")] == [spec["white"], spec["black"]]
            assert int(game.headers["Round"]) == spec["round"]
            accepted = []
            for side in ("white", "black"):
                row = next(rows)
                assert row["event"] == "init" and row["engine"] == spec[side]
                expected = {"ready": True, "network": plan["weights"][spec[side]]}
                ok = row["ready"] == expected and row["elapsed_ms"] <= 30000 and row["error"] is None
                assert row["accepted"] == ok
                accepted.append(ok)
            board = game.board()
            clocks = dict.fromkeys(chess.COLORS, 120000)
            for move in game.mainline_moves():
                row = next(rows)
                assert row["event"] == "move" and row["failure"] is None
                assert row["response"]["move"] == move.uci() and move in board.legal_moves
                before = clocks[board.turn]
                assert row["request"] == {"fen": board.fen(), "time_left_ms": int(before)}
                assert 0 <= row["elapsed_ms"] <= before
                clocks[board.turn] = before - row["elapsed_ms"] + 500
                assert clocks[board.turn] == row["after_ms"]
                board.push(move)
            end = next(rows)
            assert end["event"] == "game" and end["pair"] == spec["round"]
            assert end["termination"] == record["termination"] == game.headers["Termination"]
            if not all(accepted):
                assert not board.move_stack and end["termination"] == "init_failure"
                result = "void" if not any(accepted) else "1-0" if accepted[0] else "0-1"
            elif board.outcome():
                result = board.result()
            else:
                assert board.is_repetition(3) or board.is_fifty_moves()
                result = "1/2-1/2"
            assert result == record["result"] == end["result"]
            assert game.headers["Result"] == ("*" if result == "void" else result)
            if all(accepted):
                white = {"1-0": 1, "0-1": 0, "1/2-1/2": .5}[result]
                score = white if spec["white"] == spec["arm"] else 1 - white
                assert score == record["score"]
                yield spec, score
            else:
                yield spec, None
        assert chess.pgn.read_game(stream) is None and next(rows, None) is None


def check(name):
    folder = ROOT / name
    plan = read(folder / "plan.json")
    summary = read(folder / "SUMMARY.json")
    direct = name == "direct"
    candidate = "candidate" if direct else "epoch4"
    assert plan["weights"][candidate] == CANDIDATE
    assert plan["timing"] == dict(initial_ms=120000, increment_ms=500, max_ply=600)
    blocks = defaultdict(dict)
    totals = defaultdict(Counter)
    for cpu in plan["lanes"]:
        for spec, score in replay(folder / f"cpu{cpu}", plan["schedule"][str(cpu)], plan):
            arm = spec["arm"]
            key = (arm, spec["white"] == arm)
            block = blocks[spec["fen"]]
            assert key not in block
            block[key] = score
            totals[arm][score] += 1
    assert all(len(block) == (2 if direct else 4) for block in blocks.values())
    assert sum(sum(counts.values()) for counts in totals.values()) == summary["games"]
    failed = sum(counts[None] for counts in totals.values())
    if failed:
        assert name == "thinkpad" and failed == 27 and not summary["usable_as_strength_screen"]
        assert sum(counts[.5] for counts in totals.values()) == 5
        print(name, "27 startup failures, 5 draws. Excluded.")
        return
    for arm, counts in totals.items():
        wdl = [counts[s] for s in (1, .5, 0)]
        expected = summary["wdl"]
        assert wdl == (expected if direct else [expected[arm][k] for k in ("win", "draw", "loss")])
        print(name, arm, "W/D/L", wdl)
    values = []
    for block in blocks.values():
        def paired(arm):
            return (block[arm, True] + block[arm, False]) / 2
        values.append(paired(candidate) - (0 if direct else paired("pin")))
    assert len(values) == 24
    rng = random.Random(12122026)
    samples = sorted(mean(rng.choices(values, k=len(values))) for _ in range(20000))
    interval = [samples[500], samples[19499]]
    assert interval == summary["paired_95" if direct else "bootstrap_95_score_interval"]
    assert abs(mean(values) - summary["score" if direct else "paired_score_difference"]) < 1e-9
    print(name, "score" if direct else "difference", mean(values), interval)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled.")
    train = ROOT / "training"
    assert sha((train / "fast/run/epoch-4.npz").read_bytes()) == CANDIDATE
    for file, expected in read(train / "assessment/evidence.json").items():
        assert sha((train / "assessment" / file).read_bytes()) == expected, file
    for name in ("direct", "v9", "thinkpad"):
        check(name)
