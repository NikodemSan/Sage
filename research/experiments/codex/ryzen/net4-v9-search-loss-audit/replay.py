"""Replay the independently graded game positions using the original Sage packages."""

import argparse
import os
import shutil
import sys

from nominate import MATCH, ROOT, chess, load_games, pin, read, sha, write


SOURCE_FILES = ("agent.py", "sl_spec.py", "weights.npz", "zboard.py", "zengine.py", "zeval.py", "zsearch.py")


def replay(arm, cpu):
    pin(cpu)
    case, = [row for row in read(ROOT / "nomination.json")["cases"] if row["arm"] == arm]
    game = load_games()[case["round"]]
    source = MATCH.parent / "engines" / arm
    directory = ROOT / "engines" / arm
    directory.mkdir(parents=True, exist_ok=True)
    expected = read(MATCH / "plan.json")["files"][arm]
    for name in SOURCE_FILES:
        assert sha(source / name) == expected[name], name
        if not (directory / name).exists():
            shutil.copy2(source / name, directory / name)
        assert sha(directory / name) == expected[name], name
    os.environ["NUMBA_CACHE_DIR"] = str(directory / "numba-cache")
    sys.path.insert(0, str(directory))
    import agent

    def analyse(board, depth):
        engine = agent.ENGINE
        fen = board.fen()
        move, score, completed = engine.search(fen, 60_000, 90_000, max_depth=depth)
        assert chess.Move.from_uci(move) in board.legal_moves
        pv = agent.zsearch.find_pv(engine.bd, engine.st, engine.undo, engine.hs, engine.tt, max_len=16)
        return dict(move=move, score=score, completed=completed, pv=pv, info=engine.last_info)

    actual = case["historical"]["response"]
    target_depth = actual["depth"] + 2
    result = dict(arm=arm, cpu=cpu, round=case["round"], history_root=case["history_root"],
                  history_uci=case["history_uci"], source={name: expected[name] for name in SOURCE_FILES},
                  harness_sha256=sha(ROOT / "replay.py"), nomination_sha256=sha(ROOT / "nomination.json"),
                  target_depth=target_depth, historical=actual, runs={})
    for mode in ("archive-prior-depth", "history-only"):
        engine = agent.ENGINE
        engine.new_game()
        engine.sinfo[:] = 0
        board = chess.Board(case["history_root"])
        prior = []
        for row, uci in zip(game["moves"], case["history_uci"]):
            assert board.fen() == row["request"]["fen"] and uci == row["response"]["move"]
            if row["engine"] == arm:
                reply = row["response"]
                if mode == "archive-prior-depth" and reply["depth"] and not reply["tablebase"]:
                    prior.append(dict(ply=row["ply"], historical=reply, replay=analyse(board, reply["depth"])))
                else:
                    engine.set_position(board.fen())
            board.push_uci(uci)
            if row["engine"] == arm:
                engine.set_position(board.fen())
        assert board.fen() == case["historical"]["request"]["fen"]
        run = analyse(board, target_depth)
        result["runs"][mode] = dict(prior=prior, target=run)
        print(arm, mode, [(it["depth"], it["move"], it["score_cp"], it["nodes"])
                          for it in run["info"]["iterations"] if it["depth"] >= actual["depth"] - 2], flush=True)
    write(ROOT / "raw" / f"replay-{arm}.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arm", choices=("pin", "pawn-key"))
    parser.add_argument("cpu", type=int)
    args = parser.parse_args()
    replay(args.arm, args.cpu)
