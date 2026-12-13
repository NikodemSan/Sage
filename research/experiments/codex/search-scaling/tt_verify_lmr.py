"""Screen full-depth confirmation of close reduced fail-lows caused by a shallow TT lower bound."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
import io
from pathlib import Path

from force_root import substitute
from matched_state import engine_for
from probe import CPUS, choices, digest, read, write
from trace_reply import prepare as prepare_trace
from tt_provenance import CASES


SELECTED = (16, 20, 17, 18, 13)
CONTROLS = (0, 3, 6, 9, 12, 15)
MARGIN = 20


def prepare(source, scratch, study):
    prepare_trace(source, scratch, study / "raw")
    path = scratch / "zsearch.py"
    code = path.read_text(encoding="utf-8")
    code = substitute(code, "SI_SIZE = SI_TRACE_ORDER + 1", """SI_V_MARGIN, SI_V_CUT_NODE, SI_V_CUT_DEPTH, SI_V_CUT_PLY, SI_V_TRIES, SI_V_RAISED = range(SI_TRACE_ORDER + 1, SI_TRACE_ORDER + 7)
SI_SIZE = SI_V_RAISED + 1""")
    code = substitute(code, """        if use_bound:
            return tt_score""", """        if use_bound:
            if sinfo[SI_V_MARGIN] and tt_flag == TT_LOWER:
                sinfo[SI_V_CUT_NODE] = sinfo[SI_NODES]
                sinfo[SI_V_CUT_DEPTH] = tt_depth
                sinfo[SI_V_CUT_PLY] = ply
            return tt_score""")
    code = substitute(code, "        score = 0\n        while True:\n            c_depth", """        score = 0
        verifying_fail_low = False
        while True:
            c_depth""")
    condition = """            if sinfo[SI_STOP] or score <= alpha:
                break
            if stage == 0:"""
    code = substitute(code, condition, """            if sinfo[SI_STOP]:
                break
            if verifying_fail_low and stage == 1:
                if score > alpha:
                    sinfo[SI_V_RAISED] += 1
                if traced and ply < sinfo[SI_TRACE_LEN] and hs[hl + ply + 1] == sinfo[SI_TRACE_KEYS + ply]:
                    print("verified", sinfo[SI_TRACE_ITER], ply, m, alpha, score)
            if score <= alpha:
                # A direct lower-bound hit at the reduced child certifies only the
                # reduced search. Preserve the normal full-depth cutoff rules.
                if (stage == 0 and is_quiet and sinfo[SI_V_MARGIN] and 0 <= alpha - score <= sinfo[SI_V_MARGIN]
                        and sinfo[SI_V_CUT_NODE] == sinfo[SI_NODES] == root_n0 + 1
                        and sinfo[SI_V_CUT_PLY] == ply + 1 and sinfo[SI_V_CUT_DEPTH] < new_depth + int(gives_check)):
                    sinfo[SI_V_TRIES] += 1
                    verifying_fail_low = True
                    if traced and ply < sinfo[SI_TRACE_LEN] and hs[hl + ply + 1] == sinfo[SI_TRACE_KEYS + ply]:
                        print("verify", sinfo[SI_TRACE_ITER], ply, m, c_depth, new_depth, sinfo[SI_V_CUT_DEPTH], alpha, score)
                    stage = 1
                    continue
                break
            if stage == 0:""")
    path.write_text(code, encoding="utf-8", newline="\n")
    path = scratch / "zengine.py"
    code = path.read_text(encoding="utf-8")
    code = substitute(code, "trace_order=0) ->", "trace_order=0, verify_margin=0) ->")
    code = substitute(code, "        if trace_move:\n", "        self.sinfo[zs.SI_V_MARGIN] = verify_margin\n        if trace_move:\n")
    path.write_text(code, encoding="utf-8", newline="\n")


def worker(scratch, study, cpu, indices):
    import chess

    engine = engine_for(scratch, cpu)
    import zboard as zb
    import zsearch as zs

    raw = study / "raw"
    cases = read(raw / "cases.json")
    baseline = choices(raw)["net4"]
    oracle = {row["case"]: row["candidates"]["22"] for path in raw.glob("oracle-cpu*.json") for row in read(path)["rows"]}
    result = []
    for index in indices:
        case = cases[index]
        root = chess.Board(case["fen"])
        line, _ = CASES.get(index, ((oracle[index][0]["pv"][0],), ()))
        keys = []
        for move in line:
            root.push_uci(move)
            zb.set_fen(engine.bd, engine.st, root.fen(en_passant="fen"))
            keys.append(int(zb.compute_hash(engine.bd, engine.st)))
        arms = {}
        for label, margin in (("reference", 0), ("confirm", MARGIN)):
            engine.new_game()
            engine.sinfo[:] = 0
            engine.last_move = 0
            stream = io.StringIO()
            with redirect_stdout(stream):
                engine.search(case["fen"], 60000, 60000, max_depth=18, allow_rescue=False, trace_move=line[0],
                              trace_keys=tuple(keys), verify_margin=margin)
            assert not engine.last_info["stats"]["stop"]
            iterations = [{k: v for k, v in row.items() if k != "ms"} for row in engine.last_info["iterations"]]
            assert iterations[-1]["depth"] == 18
            if not margin:
                assert iterations == baseline[index]["iterations"]
            trace = [row for row in stream.getvalue().splitlines() if row.split()[:1] in (["verify"], ["verified"])]
            arms[label] = dict(iterations=iterations, tried=int(engine.sinfo[zs.SI_V_TRIES]),
                               raised=int(engine.sinfo[zs.SI_V_RAISED]), trace=trace)
        result.append(dict(case=index, game=case["game"], fen=case["fen"], group="selected" if index in SELECTED else "control",
                           trace_line=line, oracle=oracle[index], **arms))
    return result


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
