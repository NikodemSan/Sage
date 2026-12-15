"""Compare the two replies to 12.Ng5+ in the reproduced Vienna loss."""

import os
import shutil
import sys

from nominate import ORACLE_SHA, ROOT, STOCKFISH, chess, oracle_search, pin, read, sha, write
from replay import SOURCE_FILES


def substitute(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def run():
    pin(4)
    case = next(row for row in read(ROOT / "nomination.json")["cases"] if row["arm"] == "pin")
    replay = read(ROOT / "raw" / "replay-pin.json")
    original = ROOT / "engines" / "pin"
    target = ROOT / "engines" / "pin-reply"
    target.mkdir()
    for name in SOURCE_FILES:
        assert sha(original / name) == replay["source"][name]
        shutil.copy2(original / name, target / name)
    path = target / "zsearch.py"
    code = substitute(path.read_text(encoding="utf-8"), "SI_SIZE = 12", "SI_FORCE_ROOT = 12\nSI_SIZE = 13")
    code = substitute(code, "        if m == excluded:\n            continue\n",
                      "        if m == excluded or (is_root and sinfo[SI_FORCE_ROOT] and m != sinfo[SI_FORCE_ROOT]):\n"
                      "            continue\n")
    path.write_text(code, encoding="utf-8", newline="\n")
    path = target / "zengine.py"
    code = substitute(path.read_text(encoding="utf-8"), "allow_rescue: bool = True) -> tuple[str, int, int]:",
                      'allow_rescue: bool = True, force_root: str = "") -> tuple[str, int, int]:')
    code = substitute(code, "        best_move = legal[0]\n        prev_best = 0\n",
                      "        if force_root:\n"
                      "            self.sinfo[zs.SI_FORCE_ROOT], = (m for m in legal if zb.move_to_uci(m) == force_root)\n"
                      "        best_move = legal[0]\n        prev_best = 0\n")
    path.write_text(code, encoding="utf-8", newline="\n")
    os.environ["NUMBA_CACHE_DIR"] = str(target / "numba-cache")
    sys.path.insert(0, str(target))

    prefix = [*case["history_uci"], "d3h7", "g8h7", "f3g5"]
    replies = ("e7g5", "h7g6")
    assert case["grades"]["22"]["played"]["pv"][:4] == [*prefix[-3:], replies[0]]
    base = replay["runs"]["archive-prior-depth"]["target"]
    assert base["pv"][:4] == [*prefix[-3:], replies[1]]
    assert sha(STOCKFISH) == ORACLE_SHA
    plan = dict(case_round=case["round"], original_harness_sha256=sha(ROOT / "replay.py"),
                original_replay_sha256=sha(ROOT / "raw" / "replay-pin.json"),
                harness_sha256=sha(ROOT / "reply.py"), stockfish_sha256=sha(STOCKFISH),
                files={name: sha(target / name) for name in SOURCE_FILES},
                prefix=prefix, replies=replies, sage_depth=18, oracle_depths=[20, 22], cpu=4)
    write(ROOT / "reply-plan.json", plan)

    import agent

    engine = agent.ENGINE

    def reset_at(moves, prime=False):
        engine.new_game()
        engine.sinfo[:] = 0
        board = chess.Board(case["history_root"])
        for i, move in enumerate(moves):
            if i == 0 and prime:
                engine.search(board.fen(), 60_000, 90_000, max_depth=19)
            if not prime:
                engine.set_position(board.fen())
            board.push_uci(move)
            if prime and i == 0:
                engine.set_position(board.fen())
        return board

    def analyse(board, depth, force_root=""):
        move, score, actual_depth = engine.search(board.fen(), 60_000, 90_000, max_depth=depth, force_root=force_root)
        assert actual_depth == depth and not engine.last_info["stats"]["stop"]
        assert not force_root or move == force_root
        trace = [{k: v for k, v in iteration.items() if k != "ms"} for iteration in engine.last_info["iterations"]]
        pv = agent.zsearch.find_pv(engine.bd, engine.st, engine.undo, engine.hs, engine.tt, max_len=16)
        return dict(move=move, score=score, nodes=engine.last_info["stats"]["nodes"], iterations=trace, pv=pv)

    root = reset_at(case["history_uci"], prime=True)
    parity = analyse(root, replay["target_depth"])
    assert parity["iterations"] == [{k: v for k, v in row.items() if k != "ms"}
                                    for row in base["info"]["iterations"]]
    sage = {}
    for reply in ("", *replies):
        board = reset_at(prefix)
        sage[reply or "unrestricted"] = analyse(board, plan["sage_depth"], force_root=reply)
    oracle = {}
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH), cwd=STOCKFISH.parent, timeout=90) as sf:
        sf.configure({"Threads": 1, "Hash": 64})
        for depth in plan["oracle_depths"]:
            oracle[depth] = {reply: oracle_search(sf, board, chess.engine.Limit(depth=depth), chess.Move.from_uci(reply))
                             for reply in replies}
        assert all(entry["depth"] == depth and not entry["bounded"]
                   for depth, entries in oracle.items() for entry in entries.values())
    write(ROOT / "raw" / "reply.json", dict(board=board.fen(), plan_sha256=sha(ROOT / "reply-plan.json"),
                                           parity=parity, sage=sage, oracle=oracle))
    print({r: (v["move"], v["score"], v["nodes"]) for r, v in sage.items()})
    print({d: {r: v["cp"] for r, v in grades.items()} for d, grades in oracle.items()})


if __name__ == "__main__":
    run()
