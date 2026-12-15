"""Test Black's response after the two rival White continuations on move 14."""

import os
import sys

from nominate import ORACLE_SHA, ROOT, STOCKFISH, chess, oracle_search, pin, read, sha, write


def main():
    pin(0)
    source = read(ROOT / "raw" / "replay-pin.json")["source"]
    package = ROOT / "engines" / "pin"
    assert all(sha(package / name) == digest for name, digest in source.items())
    assert sha(STOCKFISH) == ORACLE_SHA
    os.environ["NUMBA_CACHE_DIR"] = str(package / "numba-cache")
    sys.path.insert(0, str(package))
    import agent

    prior = read(ROOT / "continuations-plan.json")
    sequence = [*prior["prefix"], *dict(prior["checkpoints"])["Bh6"]]
    rows = {}
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH), cwd=STOCKFISH.parent, timeout=90) as sf:
        sf.configure({"Threads": 1, "Hash": 64})
        for next_move in ("c1h6", "f1f6"):
            engine = agent.ENGINE
            engine.new_game()
            engine.sinfo[:] = 0
            board = chess.Board(prior["history_root"])
            for move in [*sequence, next_move]:
                engine.set_position(board.fen())
                board.push_uci(move)
            assert board.turn == chess.BLACK
            move, score, depth = engine.search(board.fen(), 60_000, 90_000, max_depth=18)
            assert depth == 18 and not engine.last_info["stats"]["stop"]
            grade = oracle_search(sf, board, chess.engine.Limit(depth=22))
            assert grade["depth"] == 22 and not grade["bounded"]
            pv = agent.zsearch.find_pv(engine.bd, engine.st, engine.undo, engine.hs, engine.tt, max_len=16)
            rows[next_move] = dict(fen=board.fen(), score_pov="Black", sage=dict(move=move, score=score,
                                     pv=pv, info=engine.last_info), stockfish=grade)
            print(next_move, [(it["depth"], it["move"], it["score_cp"]) for it in engine.last_info["iterations"][-3:]],
                  grade["move"], grade["cp"], flush=True)
    write(ROOT / "raw" / "bridge.json", dict(harness_sha256=sha(ROOT / "bridge.py"), source=source,
                                            continuation_plan_sha256=sha(ROOT / "continuations-plan.json"),
                                            stockfish_sha256=ORACLE_SHA, cpu=0, rows=rows))


if __name__ == "__main__":
    main()
