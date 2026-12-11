"""Trace PVS, pruning and TT exits on saved Stockfish lines in scratch builds."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import contextlib
import io
import os
from pathlib import Path
import shutil
import sys

from force_root import substitute
from probe import CPUS, choices, digest, pin, read, write


EVENTS = {
    "N": ("node", "ply", "requested_depth", "alpha", "beta", "pv", "cut", "excluded"),
    "Q": ("node", "ply", "alpha", "beta", "score"),
    "T": ("node", "flag", "tt_depth", "tt_score", "tt_move", "cutoff"),
    "S": ("node", "raw", "corrected", "static"),
    "F": ("node", "score"),
    "U": ("node", "aux", "depth", "alpha", "beta", "score"),
    "P": ("node", "move", "rule", "order", "depth", "alpha"),
    "M": ("node", "ply", "move", "order", "stage", "depth", "alpha", "beta", "score"),
    "R": ("node", "best", "move", "depth"),
    "E": ("node", "kind", "score"),
    "B": ("node", "tt_depth", "tt_score"),
    "D": ("node", "move", "reduction", "child_depth"),
    "O": ("node", "move"),
}


def instrument(search, intervention):
    search = substitute(search, "SI_SIZE = 13", """SI_TRACE_ITER, SI_TRACE_ID, SI_TRACE_MOVE, SI_TRACE_LEN, SI_TRACE_KEYS = range(13, 18)
SI_SIZE = SI_TRACE_KEYS + 8


@njit(cache=False, inline='always')
def on_trace(hs, hl, ply, sinfo):
    if sinfo[SI_TRACE_ITER] != 18 or ply > sinfo[SI_TRACE_LEN] or sinfo[SI_TRACE_MOVE] == 0:
        return False
    for step in range(ply):
        if hs[hl + step + 1] != sinfo[SI_TRACE_KEYS + step]:
            return False
    return True""")
    search = substitute(search, "SI_SIZE = SI_TRACE_KEYS + 8", """SI_TRACE_LMR = SI_TRACE_KEYS + 8
SI_TRACE_TT = SI_TRACE_LMR + 1
SI_TRACE_ORDER = SI_TRACE_TT + 1
SI_SIZE = SI_TRACE_ORDER + 1""")
    first, rest = search.split("def negamax(", 1)
    body, tail = rest.split("def find_pv(", 1)
    body = substitute(body, "    side = st[ST_SIDE]\n", """    traced = on_trace(hs, hl, ply, sinfo)
    trace_id = 0
    if traced:
        sinfo[SI_TRACE_ID] += 1
        trace_id = sinfo[SI_TRACE_ID]
        print("N", trace_id, ply, depth, alpha, beta, int(pv_node), int(cut_node), excluded)
    side = st[ST_SIDE]
""")
    body = substitute(body, "            return 0\n        if ply >= 120:",
                      '            if traced:\n                print("E", trace_id, 1, 0)\n            return 0\n        if ply >= 120:')
    body = substitute(body, "        return qsearch(bd, st, undo, hs, mvbuf, scbuf, alpha, beta, sinfo, tinfo, tt, caphist, sbuf, corr,\n"
                      "                       mode, tbl_mg, tbl_eg, acc, w1, w2, b2)",
                      "        value = qsearch(bd, st, undo, hs, mvbuf, scbuf, alpha, beta, sinfo, tinfo, tt, caphist, sbuf, corr,\n"
                      '                        mode, tbl_mg, tbl_eg, acc, w1, w2, b2)\n'
                      '        if traced:\n            print("Q", trace_id, ply, alpha, beta, value)\n        return value')
    body = substitute(body, "        if not pv_node and tt_depth >= depth:\n"
                      "            if tt_flag == TT_EXACT or (tt_flag == TT_LOWER and tt_score >= beta) or (tt_flag == TT_UPPER and tt_score <= alpha):\n"
                      "                return tt_score",
                      "        use_bound = not pv_node and tt_depth >= depth and (tt_flag == TT_EXACT or\n"
                      "                    (tt_flag == TT_LOWER and tt_score >= beta) or (tt_flag == TT_UPPER and tt_score <= alpha))\n"
                      '        if traced:\n            print("T", trace_id, tt_flag, tt_depth, tt_score, tt_move, int(use_bound))\n'
                      "        if use_bound:\n            return tt_score")
    if intervention:
        mark = "    score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move)\n"
        body = substitute(body, mark, mark + """    if traced and ply == 4 and sinfo[SI_TRACE_ORDER]:
        for trace_i in range(n):
            if mv[trace_i] == sinfo[SI_TRACE_ORDER]:
                sc[trace_i] = SC_TT + 1
                print("O", trace_id, mv[trace_i])
                break
""")
        body = substitute(body, "        if use_bound:\n            return tt_score",
                          "        if use_bound:\n"
                          "            if traced and ply == sinfo[SI_TRACE_TT]:\n"
                          '                print("B", trace_id, tt_depth, tt_score)\n'
                          "            else:\n                return tt_score")
        body = substitute(body, "        # PVS with LMR.",
                          "        if traced and ply == sinfo[SI_TRACE_LMR] and red > 0 and ply < sinfo[SI_TRACE_LEN]:\n"
                          "            if hs[hl + ply + 1] == sinfo[SI_TRACE_KEYS + ply]:\n"
                          '                print("D", trace_id, m, red, new_depth)\n'
                          "                red = 0\n"
                          "        # PVS with LMR.")
    body = substitute(body, "    improving = False\n",
                      '    if traced:\n        print("S", trace_id, raw, ss[row, SS_EVAL], static_eval)\n    improving = False\n')
    body = substitute(body, "            return static_eval\n",
                      '            if traced:\n                print("F", trace_id, static_eval)\n            return static_eval\n')
    body = substitute(body, "        if aux == 1:\n            unmake_null(st, undo)\n",
                      '        if traced:\n            print("U", trace_id, aux, a_depth, a_alpha, a_beta, v)\n'
                      "        if aux == 1:\n            unmake_null(st, undo)\n")
    for kind, condition in enumerate((
        "if depth <= 8 and legal >= lmp_limit:",
        "if not incheck and lmr_d <= 8 and static_eval + FUT_BASE + FUT_MULT * lmr_d <= alpha:",
        "if lmr_d <= 4 and hscore < -HIST_PRUNE * depth:",
        "if lmr_d <= 8 and not see_ge(bd, m, -SEE_QUIET * lmr_d * lmr_d, sbuf):",
        "elif depth <= 8 and move_score < SC_GOOD_CAP and not see_ge(bd, m, -SEE_CAPTURE * depth, sbuf):",
    ), 1):
        indent = " " * (16 if kind == 5 else 20)
        body = substitute(body, condition + f"\n{indent}continue",
                          condition + f'\n{indent}if traced:\n{indent}    print("P", trace_id, m, {kind}, legal + 1, depth, alpha)\n{indent}continue')
    body = substitute(body, "            if sinfo[SI_STOP] or score <= alpha:\n",
                      '            if traced and (not is_root or m == sinfo[SI_TRACE_MOVE]):\n'
                      '                print("M", trace_id, ply, m, legal, stage, c_depth, alpha, beta, score)\n'
                      "            if sinfo[SI_STOP] or score <= alpha:\n")
    body = substitute(body, "    return best\n", '    if traced:\n        print("R", trace_id, best, best_move, depth)\n    return best\n')
    return first + "def negamax(" + body + "def find_pv(" + tail


def prepare(source, scratch, raw, intervention=False):
    plan = read(raw / "forced-plan.json")
    assert all(digest(source / name) == sha for name, sha in plan["hashes"]["net4"].items())
    shutil.copytree(source, scratch)
    search, driver = scratch / "zsearch.py", scratch / "zengine.py"
    search.write_text(instrument(search.read_text(encoding="utf-8"), intervention), encoding="utf-8", newline="\n")
    body = substitute(driver.read_text(encoding="utf-8"), 'force_root: str = "")',
                      'force_root: str = "", trace_move: str = "", trace_keys: tuple = (), trace_lmr=-1, trace_tt=-1, trace_order=0)')
    body = substitute(body, "        best_move = legal[0]\n        prev_best = 0\n", """        if trace_move:
            self.sinfo[zs.SI_TRACE_MOVE], = (m for m in legal if zb.move_to_uci(m) == trace_move)
            self.sinfo[zs.SI_TRACE_LEN] = len(trace_keys)
            self.sinfo[zs.SI_TRACE_KEYS:zs.SI_TRACE_KEYS + len(trace_keys)] = trace_keys
            self.sinfo[zs.SI_TRACE_LMR] = trace_lmr
            self.sinfo[zs.SI_TRACE_TT] = trace_tt
            self.sinfo[zs.SI_TRACE_ORDER] = trace_order
        best_move = legal[0]
        prev_best = 0
""")
    body = substitute(body, "        while depth <= max_depth and not self.abort:\n",
                      "        while depth <= max_depth and not self.abort:\n            self.sinfo[zs.SI_TRACE_ITER] = depth\n")
    driver.write_text(body, encoding="utf-8", newline="\n")


def trace_worker(scratch, raw, selected, cpu, treatment=None, knight_line=False):
    pin(cpu)
    for name in tuple(os.environ):
        if name.upper().startswith("SAGE_"):
            del os.environ[name]
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path.insert(0, str(scratch))
    from agent import ENGINE as engine
    import chess
    import zboard

    index = selected["case"]
    case = read(raw / "cases.json")[index]
    oracle = [row for file in raw.glob("oracle-cpu*.json") for row in read(file)["rows"] if row["case"] == index]
    line = oracle[0]["candidates"]["22"][0]["pv"][:8]
    assert line[0] == selected["move"]
    if knight_line:
        assert case["game"] == 283
        line = [*line[:3], "h6f7"]
    board = chess.Board(case["fen"])
    keys = []
    for move in line:
        board.push_uci(move)
        zboard.set_fen(engine.bd, engine.st, board.fen(en_passant="fen"))
        keys.append(int(zboard.compute_hash(engine.bd, engine.st)))
    order = 0
    if treatment and "order" in treatment[0]:
        assert knight_line and len(keys) == 4
        count = zboard.gen_moves(engine.bd, engine.st, engine.mvbuf[0], False)
        order, = (m for m in engine.mvbuf[0, :count] if zboard.move_to_uci(m) == "g5e7")
    original = choices(raw)["net4"][index]["iterations"]
    forced = [row for file in raw.glob("forced-net4-*.json") for row in read(file)["results"] if row["case"] == index]
    expected = {"ordinary": original, "isolated": forced[0]["forced"][line[0]]}
    variants = {"ordinary": (-1, -1), "isolated": (-1, -1)} if treatment is None else {treatment[0]: treatment[1:]}
    results = {}
    for mode, (lmr, tt) in variants.items():
        engine.new_game()
        engine.sinfo[:] = 0
        engine.last_move = 0
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            engine.search(case["fen"], 60000, 60000, max_depth=18, allow_rescue=False, trace_move=line[0], trace_keys=tuple(keys),
                          force_root=line[0] if mode == "isolated" else "", trace_lmr=lmr, trace_tt=tt, trace_order=order)
        now = [{k: v for k, v in row.items() if k != "ms"} for row in engine.last_info["iterations"]]
        assert now[-1]["depth"] == 18 and not engine.last_info["stats"]["stop"]
        if mode in expected:
            assert now == expected[mode], (index, mode)
        else:
            assert now[:-1] == original[:-1], (index, mode)
        events = []
        for event in stream.getvalue().splitlines():
            kind, *values = event.split()
            record = dict(zip(EVENTS[kind], map(int, values), strict=True))
            for field in ("move", "tt_move", "excluded"):
                if record.get(field):
                    record[field] = zboard.move_to_uci(record[field])
            events.append(dict(event=kind, **record))
        assert events and any(row["event"] == "M" and row["move"] == line[0] for row in events)
        results[mode] = dict(events=events, iterations=now)
    file = f"reply-{index}.json" if treatment is None else f"probe-{index}-{treatment[0]}.json"
    if knight_line:
        file = f"knight-{file}"
    write(raw / file, dict(index=index, game=case["game"], oracle_line=line, variants=results, cpu=cpu,
                           treatment=treatment, source={name: digest(scratch / name) for name in ("zsearch.py", "zengine.py")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("--intervene", action="store_true")
    parser.add_argument("--extend", action="store_true")
    parser.add_argument("--knight-line", action="store_true")
    parser.add_argument("--order", action="store_true")
    args = parser.parse_args()
    source, scratch, raw = args.source.resolve(), args.scratch.resolve(), args.raw.resolve()
    prepare(source, scratch, raw, args.intervene)
    selected = {row["case"]: row for row in read(raw / "forced-plan.json")["cases"]}
    waves = [[(i, None) for i in selected]]
    if args.intervene:
        waves = [[(16, ("skip-tt", -1, 3)), (16, ("full-depth", 2, -1)), (16, ("both", 2, 3)),
                  (17, ("skip-tt", -1, 1)), (18, ("full-depth", 1, -1)), (20, ("full-depth", 4, -1))],
                 [(17, ("full-depth", 4, -1)), (13, ("full-depth", 2, -1))]]
    if args.extend:
        assert args.intervene
        waves = [[(17, ("skip-child-tt", -1, 5)), (20, ("skip-tt", -1, 5)),
                  (17, ("both", 4, 5)), (20, ("both", 4, 5))]]
    if args.knight_line:
        assert args.intervene
        waves = [[(16, None), (16, ("skip-tt", -1, 3)), (16, ("full-depth", 2, -1))]]
    if args.order:
        assert args.knight_line
        waves = [[(16, ("skip-tt-and-order", -1, 3)), (16, ("full-depth-and-order", 2, -1))]]
    for wave in waves:
        with ProcessPoolExecutor(max_workers=len(wave)) as pool:
            tasks = [pool.submit(trace_worker, scratch, raw, selected[index], cpu, treatment, args.knight_line)
                     for (index, treatment), cpu in zip(wave, CPUS)]
            for task in tasks:
                task.result()
