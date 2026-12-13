"""Compare warm and cold challenger rechecks and an equal-node ordinary continuation."""

import argparse
from contextlib import redirect_stdout
import io
from pathlib import Path

from force_root import substitute
from matched_state import HISTORY, engine_for
from probe import digest, read, write
from tt_root_review import prepare as prepare_review


def prepare(source, scratch, study):
    prepare_review(source, scratch, study)
    path = scratch / "zengine.py"
    code = path.read_text(encoding="utf-8")
    code = substitute(code, "review_cap=0) ->", "review_cap=0, review_start=1) ->")
    code = substitute(code, "        depth = 1\n        prev_score = 0", "        depth = review_start\n        prev_score = 0")
    path.write_text(code, encoding="utf-8", newline="\n")


def run(scratch, evidence, out):
    import numpy as np

    main = engine_for(scratch, 0)
    import zsearch as zs
    from zengine import Engine

    private = Engine()
    for name in ("mode", "w1", "b1", "w2", "b2", "tbl_mg", "tbl_eg"):
        setattr(private, name, getattr(main, name))
    private.acc = np.zeros_like(main.acc)

    case, = (row for row in read(evidence)["rows"] if row["game"] == 283)
    selected = case["focused"]
    challenger = selected["challenger"]["uci"]
    cap = selected["cap"]
    main.new_game()
    with redirect_stdout(io.StringIO()):
        main.search(case["fen"], 60000, 60000, max_depth=18, allow_rescue=False)
    iteration_rows = lambda e: [{k: v for k, v in row.items() if k != "ms"} for row in e.last_info["iterations"]]
    assert iteration_rows(main) == case["iterations"]

    def replay(label, force="", warm=False, depth=18, start=1, limit=cap):
        private.new_game()
        private.sinfo[:] = 0
        private.last_move = 0
        if warm:
            for name in ("tt", "corr", *HISTORY):
                getattr(private, name)[:] = getattr(main, name)
            private.sinfo[zs.SI_GEN] = main.sinfo[zs.SI_GEN]
        with redirect_stdout(io.StringIO()):
            move, score, reached = private.search(case["fen"], 60000, 60000, max_depth=depth, allow_rescue=False,
                                                  force_root=force, review_cap=limit, review_start=start)
        nodes = int(private.sinfo[zs.SI_NODES])
        assert nodes <= limit and (not force or move == force)
        assert np.array_equal(main.bd, private.bd) and np.array_equal(main.st, private.st)
        return dict(label=label, warm=warm, force=force, start=start, limit=limit, nodes=nodes, move=move,
                    score=score, depth=reached, stopped=bool(private.sinfo[zs.SI_STOP]), iterations=iteration_rows(private))

    subsequent_cap = case["iterations"][-1]["nodes"] + selected["cold"]["nodes"]
    control = [
        replay("cold-iterative", force=challenger),
        replay("warm-iterative", force=challenger, warm=True),
        replay("cold-single-depth", force=challenger, start=18),
        replay("ordinary-equal-total", depth=19, limit=subsequent_cap),
    ]
    assert control[0]["iterations"] == selected["cold"]["iterations"]
    assert control[-1]["iterations"][:18] == case["iterations"]
    write(out, dict(fen=case["fen"], game=283, rows=control,
                    source={name: digest(scratch / name) for name in ("zsearch.py", "zengine.py", "weights.npz")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "scratch", "study", "evidence", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    source, scratch, study, evidence, out = (p.resolve() for p in
                                            (args.source, args.scratch, args.study, args.evidence, args.out))
    prepare(source, scratch, study)
    run(scratch, evidence, out)
