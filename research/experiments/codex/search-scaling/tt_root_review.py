"""Screen a bounded full-window second look at a promising reduced root fail-low."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
import io
from pathlib import Path
import time

from force_root import substitute
from matched_state import ARRAYS, HISTORY, engine_for
from probe import CPUS, choices, digest, read, write
from trace_reply import prepare as prepare_trace
from tt_verify_lmr import CONTROLS, MARGIN, SELECTED


def prepare(source, scratch, study):
    prepare_trace(source, scratch, study / "raw")
    path = scratch / "zsearch.py"
    code = path.read_text(encoding="utf-8")
    code = substitute(code, "SI_SIZE = SI_TRACE_ORDER + 1", "SI_REVIEW_CAP = SI_TRACE_ORDER + 1\nSI_SIZE = SI_REVIEW_CAP + 1")
    timer = "def check_time(sinfo, tinfo):\n"
    code = substitute(code, timer, timer + """    if sinfo[SI_REVIEW_CAP] and sinfo[SI_NODES] >= sinfo[SI_REVIEW_CAP]:
        sinfo[SI_STOP] = 1
        return
""")
    code = substitute(code, "            if sinfo[SI_STOP] or score <= alpha:\n",
                      """            if is_root and sinfo[SI_TRACE_ITER] == 18:
                print("root_review_move", m, legal, stage, c_depth, alpha, score)
            if sinfo[SI_STOP] or score <= alpha:
""")
    path.write_text(code, encoding="utf-8", newline="\n")
    path = scratch / "zengine.py"
    code = path.read_text(encoding="utf-8")
    code = substitute(code, "trace_order=0) ->", "trace_order=0, review_cap=0) ->")
    code = substitute(code, "        if trace_move:\n", "        self.sinfo[zs.SI_REVIEW_CAP] = review_cap\n        if trace_move:\n")
    path.write_text(code, encoding="utf-8", newline="\n")


def worker(scratch, study, cpu, indices):
    engine = engine_for(scratch, cpu)
    import chess
    import numpy as np
    import zboard as zb
    import zsearch as zs
    from zengine import Engine

    private = Engine()
    for name in ("mode", "w1", "b1", "w2", "b2", "tbl_mg", "tbl_eg"):
        setattr(private, name, getattr(engine, name))
    private.acc = np.zeros_like(engine.acc)

    raw = study / "raw"
    cases = read(raw / "cases.json")
    baseline = choices(raw)["net4"]
    oracle = {row["case"]: row["candidates"]["22"] for path in raw.glob("oracle-cpu*.json") for row in read(path)["rows"]}
    results = []
    for index in indices:
        case = cases[index]
        engine.new_game()
        engine.sinfo[:] = 0
        engine.last_move = 0
        stream = io.StringIO()
        with redirect_stdout(stream):
            engine.search(case["fen"], 60000, 60000, max_depth=18, allow_rescue=False)
        iterations = [{k: v for k, v in row.items() if k != "ms"} for row in engine.last_info["iterations"]]
        assert not engine.last_info["stats"]["stop"] and iterations == baseline[index]["iterations"]
        incumbent = iterations[-1]
        root = []
        for line in stream.getvalue().splitlines():
            if line.startswith("root_review_move "):
                move, order, stage, depth, alpha, score = map(int, line.split()[1:])
                root.append(dict(move=move, uci=zb.move_to_uci(move), order=order, stage=stage, depth=depth,
                                 alpha=alpha, score=score))
        last = next(i for i in range(len(root) - 1, -1, -1) if root[i]["order"] == 1)
        final_pass = root[last:]
        threshold = incumbent["score_cp"]
        candidates = [item for i, item in enumerate(final_pass)
                      if item["stage"] == 0 and (i + 1 == len(final_pass) or final_pass[i + 1]["move"] != item["move"])
                      and item["uci"] != incumbent["move"] and 0 <= threshold - item["score"] <= MARGIN]
        candidates.sort(key=lambda row: (-row["score"], row["order"]))
        # Spend at most 5% of the completed search, with an absolute 25k node ceiling.
        cap = min(25000, incumbent["nodes"] // 20)
        def warm(candidate, remaining):
            a = {name: getattr(engine, name).copy() for name in ARRAYS}
            a["tinfo"][0] = time.perf_counter() + 10
            sinfo = a["sinfo"]
            for key in (zs.SI_NODES, zs.SI_STOP, zs.SI_CHECK, zs.SI_TRACE_ITER):
                sinfo[key] = 0
            sinfo[zs.SI_FORCE_ROOT] = candidate["move"]
            sinfo[zs.SI_REVIEW_CAP] = remaining
            # A wide enough PV window also prevents an immediate root TT return.
            alpha, beta = threshold - MARGIN, threshold + MARGIN + 1
            score = zs.negamax(a["bd"], a["st"], a["undo"], a["hs"], a["mvbuf"], a["scbuf"], 18, alpha, beta,
                               sinfo, a["tinfo"], a["tt"], a["killers"], a["history"], a["cont"], a["caphist"],
                               a["counter"], a["ss"], a["sbuf"], a["corr"], engine.mode, engine.tbl_mg, engine.tbl_eg,
                               a["acc"], engine.w1, engine.w2, engine.b2, True, False)
            assert np.array_equal(a["bd"], engine.bd) and np.array_equal(a["st"], engine.st)
            stopped = bool(sinfo[zs.SI_STOP])
            assert int(sinfo[zs.SI_NODES]) <= remaining
            return dict(**candidate, recheck=int(score) if not stopped else None, nodes=int(sinfo[zs.SI_NODES]),
                        stopped=stopped, window=[alpha, beta])

        rows = []
        for candidate in candidates[:2]:
            remaining = cap - sum(row["nodes"] for row in rows)
            if remaining <= 0:
                break
            rows.append(warm(candidate, remaining))
        decision = max((row for row in rows if row["recheck"] is not None and row["recheck"] > threshold),
                       key=lambda row: row["recheck"], default=None)
        position = chess.Board(case["fen"])
        tactical = []
        for candidate in candidates:
            move = chess.Move.from_uci(candidate["uci"])
            if position.is_capture(move) and not position.gives_check(move):
                tactical.append(candidate)
        focused = None
        if tactical:
            challenger = tactical[0]
            focus_cap = min(150000, incumbent["nodes"] // 8)
            warm_result = warm(challenger, focus_cap)
            def iterative(warmed):
                private.new_game()
                private.sinfo[:] = 0
                private.last_move = 0
                assert not np.shares_memory(private.tt, engine.tt)
                if warmed:
                    for name in ("tt", "corr", *HISTORY):
                        getattr(private, name)[:] = getattr(engine, name)
                    private.sinfo[zs.SI_GEN] = engine.sinfo[zs.SI_GEN]
                with redirect_stdout(io.StringIO()):
                    move, score, depth = private.search(case["fen"], 60000, 60000, max_depth=18, allow_rescue=False,
                                                        force_root=challenger["uci"], review_cap=focus_cap)
                stopped = bool(private.sinfo[zs.SI_STOP])
                nodes = int(private.sinfo[zs.SI_NODES])
                assert nodes <= focus_cap and move == challenger["uci"]
                assert np.array_equal(private.bd, engine.bd) and np.array_equal(private.st, engine.st)
                forced = [{k: v for k, v in row.items() if k != "ms"} for row in private.last_info["iterations"]]
                accepted = depth == 18 and not stopped and score >= threshold + 25
                return dict(score=score, depth=depth, stopped=stopped, nodes=nodes, iterations=forced,
                            decision=move if accepted else incumbent["move"])

            focused = dict(challenger=challenger, cap=focus_cap, warm=warm_result, cold=iterative(False),
                           warm_iterative=iterative(True))
        results.append(dict(case=index, game=case["game"], fen=case["fen"], iterations=iterations, cap=cap,
                            final_pass=final_pass, candidates=candidates, review=rows, oracle=oracle[index],
                            decision=decision["uci"] if decision else incumbent["move"], tactical=tactical, focused=focused))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "scratch", "study", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    source, scratch, study, out = (p.resolve() for p in (args.source, args.scratch, args.study, args.out))
    prepare(source, scratch, study)
    selected = SELECTED + CONTROLS
    with ProcessPoolExecutor(max_workers=len(CPUS)) as pool:
        jobs = [pool.submit(worker, scratch, study, cpu, selected[i::len(CPUS)]) for i, cpu in enumerate(CPUS)]
        rows = [row for job in jobs for row in job.result()]
    write(out, dict(margin=MARGIN, rows=sorted(rows, key=lambda row: row["case"]),
                    source={name: digest(scratch / name) for name in ("zsearch.py", "zengine.py", "weights.npz")}))
