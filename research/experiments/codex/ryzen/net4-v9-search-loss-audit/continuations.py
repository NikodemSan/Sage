"""Grade the same played and counterfactual continuations with both engines."""

import os
import sys

from nominate import ORACLE_SHA, ROOT, STOCKFISH, chess, oracle_search, pin, read, sha, write


def run():
    pin(0)
    original = read(ROOT / "raw" / "replay-pin.json")
    reply = read(ROOT / "raw" / "reply.json")
    case = next(row for row in read(ROOT / "nomination.json")["cases"] if row["arm"] == "pin")
    package = ROOT / "engines" / "pin"
    assert all(sha(package / name) == digest for name, digest in original["source"].items())
    assert sha(STOCKFISH) == ORACLE_SHA
    os.environ["NUMBA_CACHE_DIR"] = str(package / "numba-cache")
    sys.path.insert(0, str(package))
    import agent

    historical_prefix = [*case["history_uci"], "d3h7", "g8h7", "f3g5"]
    bishop_pv = reply["oracle"]["22"]["e7g5"]["pv"]
    king_pv = reply["oracle"]["22"]["h7g6"]["pv"]
    cases = [("Bxg5", bishop_pv[:1]), ("Bh6", bishop_pv[:3]), ("g6", bishop_pv[:5]),
             ("Qxg5", bishop_pv[:7]), ("queens off", bishop_pv[:8]),
             ("Kg6", king_pv[:1]), ("Kg6 line Bxg5", king_pv[:3]), ("Qc7", king_pv[:5])]
    plan = dict(harness_sha256=sha(ROOT / "continuations.py"), replay_sha256=sha(ROOT / "raw" / "replay-pin.json"),
                reply_sha256=sha(ROOT / "raw" / "reply.json"), history_root=case["history_root"],
                prefix=historical_prefix, checkpoints=cases, oracle_sha256=ORACLE_SHA, stockfish_threads=1,
                stockfish_hash_mib=64, stockfish_depths=[20, 22], sage_depth=16, sign="Black POV", cpu=0)
    write(ROOT / "continuations-plan.json", plan)

    engine = agent.ENGINE
    results = []
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH), cwd=STOCKFISH.parent, timeout=90) as sf:
        sf.configure({"Threads": plan["stockfish_threads"], "Hash": plan["stockfish_hash_mib"]})
        for label, suffix in cases:
            engine.new_game()
            engine.sinfo[:] = 0
            board = chess.Board(plan["history_root"])
            for move in [*historical_prefix, *suffix]:
                engine.set_position(board.fen())
                board.push_uci(move)
            sign = 1 if board.turn == chess.BLACK else -1
            move, score, depth = engine.search(board.fen(), 60_000, 90_000, max_depth=plan["sage_depth"])
            assert depth == plan["sage_depth"] and not engine.last_info["stats"]["stop"]
            pv = agent.zsearch.find_pv(engine.bd, engine.st, engine.undo, engine.hs, engine.tt, max_len=16)
            grades = {}
            for oracle_depth in plan["stockfish_depths"]:
                grade = oracle_search(sf, board, chess.engine.Limit(depth=oracle_depth))
                assert grade["depth"] == oracle_depth and not grade["bounded"]
                grades[oracle_depth] = {**grade, "cp_black": sign * grade["cp"]}
            results.append(dict(label=label, fen=board.fen(), suffix=suffix, oracle=grades,
                                sage=dict(move=move, cp_black=sign * score, pv=pv, info=engine.last_info)))
            print(label, sign * score, [row["cp_black"] for row in grades.values()], move, flush=True)
    write(ROOT / "raw" / "continuations.json", dict(plan_sha256=sha(ROOT / "continuations-plan.json"), results=results))


if __name__ == "__main__":
    run()
