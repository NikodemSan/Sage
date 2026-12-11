"""Build and check pre-fade TT static evaluation on the published Net 4 sources."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


STUDY = Path(__file__).resolve().parent.parent
DIAGNOSTICS = STUDY / "tt-loss-diagnostics"
sys.path.insert(0, str(DIAGNOSTICS))
import probe as loss_probe
from probe import replace

NET = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
ARMS = ("split_same_clock", "split_cross_clock")
COUNTERS = ("pre_fade_calls", "static_hits", "cross_clock_hits", "out_of_range")
EVAL_SIGNATURE = "int8[::1], int32[::1], int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int64, int16[:, ::1], float64[::1], int32"
EVAL_PARAMS = "bd,st,mode,tbl_mg,tbl_eg,acc,ply,w1,w2,b2"


def emit(**row):
    loss_probe.emit(row)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def split_eval(source):
    pre_signature = "int8[::1], int32[::1], int32[:, :, ::1], int64, int16[:, ::1], float64[::1]"
    source = replace(source, f"@fixed(({EVAL_SIGNATURE}))\ndef evaluate({EVAL_PARAMS}):",
                     f"@fixed(({pre_signature}))\ndef evaluate_pre_fade(bd,st,acc,ply,w1,w2):")
    source = replace(source, "    result-=result*int(st[ST_HALF])//212\n",
                     "    return result\n\n\n"
                     "@njit(cache=False, inline='always')\n"
                     "def finish_evaluation(bd,st,acc,ply,h,result):\n"
                     "    result-=result*int(st[ST_HALF])//212\n"
                     "    count=acc[ply,0,h+15]\n")
    return replace(source, "\n\ndef dummy_nn():",
                   f"\n\n@fixed(({EVAL_SIGNATURE}))\n"
                   f"def evaluate({EVAL_PARAMS}):\n"
                   "    base=evaluate_pre_fade(bd,st,acc,ply,w1,w2)\n"
                   "    return finish_evaluation(bd,st,acc,ply,w1.shape[1],base)\n"
                   "\n\ndef dummy_nn():")


def split_search(source, cross_clock):
    source = replace(source, "from zeval import evaluate, nn_push",
                     "from zeval import evaluate, evaluate_pre_fade, finish_evaluation, nn_push")
    source = replace(source, "EVAL_NONE = -32001", "EVAL_NONE = -32001\nTT_STATIC_NONE = -32768")
    definitions = "\n".join(f"SI_{name.upper()} = {i}" for i, name in enumerate(COUNTERS, 12))
    source = replace(source, "SI_SIZE = 12", f"{definitions}\nSI_SIZE = {12 + len(COUNTERS)}")
    source = replace(source, "the raw static\n# eval", "the pre-fade static\n# eval")
    source = replace(source, "    tt[2 * idx] = (key & KEY_HI) | (raw_eval & 0xFFFF)",
                     "    if raw_eval < TT_STATIC_NONE or raw_eval > 32767:\n"
                     "        raw_eval = TT_STATIC_NONE\n"
                     "    tt[2 * idx] = (key & KEY_HI) | (raw_eval & 0xFFFF)")
    lookup = ("        pre_fade = int(tt_raw(tt, idx))\n" if cross_clock else
              "        if tt_hit:\n            pre_fade = int(tt_raw(tt, idx))\n")
    source = replace(source, "    raw = EVAL_NONE\n", "    raw = EVAL_NONE\n    pre_fade = TT_STATIC_NONE\n", 4)
    # In-check nodes have no static evaluation to store.
    source = replace(source, "        raw = EVAL_NONE\n    pre_fade = TT_STATIC_NONE\n",
                     "        pre_fade = TT_STATIC_NONE\n", 2)
    source = replace(source, "        tt_hit = ((data >> TT_HALF_SHIFT) & TT_HALF_MASK) == half\n",
                     "        tt_hit = ((data >> TT_HALF_SHIFT) & TT_HALF_MASK) == half\n" + lookup, 2)
    source = replace(source, "        raw = int(tt_raw(tt, idx))\n", "", 2)
    source = replace(source,
                     "        if raw == EVAL_NONE:\n"
                     "            raw = evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)\n",
                     "        if pre_fade == TT_STATIC_NONE:\n"
                     "            pre_fade = evaluate_pre_fade(bd, st, acc, ply, w1, w2)\n"
                     "            sinfo[SI_PRE_FADE_CALLS] += 1\n"
                     "            sinfo[SI_OUT_OF_RANGE] += pre_fade <= TT_STATIC_NONE or pre_fade > 32767\n"
                     "        else:\n"
                     "            sinfo[SI_STATIC_HITS] += 1\n"
                     "            sinfo[SI_CROSS_CLOCK_HITS] += not tt_hit\n"
                     "        raw = finish_evaluation(bd, st, acc, ply, w1.shape[1], pre_fade)\n", 2)
    return replace(source, "sinfo[SI_GEN], raw, half)", "sinfo[SI_GEN], pre_fade, half)", 3)


def prepare(scratch, out):
    original = scratch / "published"
    subprocess.run([sys.executable, "-B", str(STUDY / "screen.py"), "prepare", str(original)], check=True)
    plan = json.loads((STUDY / "clock-tag-paired/plan.json").read_bytes())
    manifest = json.loads((original / "sources.json").read_bytes())
    for variant, hashes in plan["sources"].items():
        assert manifest[variant] == hashes
    sources = {}
    for arm in ARMS:
        engine = scratch / arm
        shutil.copytree(original / "combination-clock/sage_epyc", engine)
        assert digest(engine / "weights.npz") == NET
        search, evaluation = engine / "zsearch.py", engine / "zeval.py"
        search.write_text(split_search(search.read_text(encoding="utf-8"), arm == ARMS[1]),
                          encoding="utf-8", newline="\n")
        evaluation.write_text(split_eval(evaluation.read_text(encoding="utf-8")),
                              encoding="utf-8", newline="\n")
        sources[arm] = {name: digest(engine / name) for name in ("zsearch.py", "zeval.py", "weights.npz")}
    out.mkdir()
    shutil.copyfile(DIAGNOSTICS / "raw/cases.json", out / "cases.json")
    (out / "manifest.json").write_text(json.dumps(sources, indent=2) + "\n", encoding="utf-8")
    (out / "source-hashes.json").write_text(
        json.dumps({arm: files["zsearch.py"] for arm, files in sources.items()}, indent=2) + "\n", encoding="utf-8")


def verify_parity(scratch, out):
    import chess
    import zeval as ze
    import zboard as zb
    from agent import ENGINE as e
    from numba import njit

    original = (scratch / "published/combination-clock/sage_epyc/zeval.py").read_text(encoding="utf-8")
    scope = dict(vars(ze))
    exec(compile(original, "published/zeval.py", "exec"), scope)
    reference = scope["evaluate"]
    finish = njit(ze.finish_evaluation.py_func)
    checked = 0
    pre_min, pre_max = 32767, -32768
    examples = {}

    def check(boards, clocks, *, refresh=True):
        nonlocal checked, pre_min, pre_max
        for board in boards:
            if refresh:
                e.set_position(board.fen(en_passant="fen"))
            ply, width = int(e.st[zb.ST_PLY]), e.w1.shape[1]
            args = (e.bd, e.st, e.mode, e.tbl_mg, e.tbl_eg, e.acc, ply, e.w1, e.w2, e.b2)
            half = int(e.st[zb.ST_HALF])
            pre_fade = ze.evaluate_pre_fade(e.bd, e.st, e.acc, ply, e.w1, e.w2)
            pre_min, pre_max = min(pre_min, pre_fade), max(pre_max, pre_fade)
            values = []
            for clock in clocks:
                e.st[zb.ST_HALF] = clock
                expected = reference(*args)
                from_cache = finish(e.bd, e.st, e.acc, ply, width, pre_fade)
                assert expected == from_cache == ze.evaluate(*args), (board.fen(), clock, expected, from_cache)
                checked += 1
                values.append(expected)
            e.st[zb.ST_HALF] = half
        return values

    cases = json.loads((out / "cases.json").read_bytes())
    fens = {" ".join(fen.split()[:4]) for case in cases for fen in case["history"]}
    check((chess.Board(fen + " 0 1") for fen in sorted(fens)), range(101))
    history_checked = checked

    for name, fen, moves in (
        ("queen_mopup", "8/8/8/8/8/6k1/8/KQ6 b - - 0 1", ("g3h3", "b1b2")),
        ("black_queen_mopup", "kq6/8/6K1/8/8/8/8/8 w - - 0 1", ("g6h6",)),
        ("bishop_knight_dark", "7k/8/8/8/8/8/8/K1B1N3 w - - 0 1", ("e1f3",)),
        ("bishop_knight_light", "7k/8/8/8/8/8/8/K2BN3 w - - 0 1", ("e1f3",)),
        ("rook_mopup_capture", "7k/8/8/8/8/8/n7/RK6 w - - 9 1", ("a1a2",)),
        ("promotion", "7k/P7/8/8/8/8/8/K7 w - - 0 1", ("a7a8q",)),
        ("en_passant", "7k/8/8/3pP3/8/8/8/K7 w - d6 0 1", ("e5d6",)),
        ("castle", "4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1", ("e1c1",)),
    ):
        board = chess.Board(fen)
        assert board.is_valid(), fen
        e.set_position(fen)
        for move in moves:
            assert chess.Move.from_uci(move) in board.legal_moves, (name, move)
            ply = int(e.st[zb.ST_PLY])
            n = zb.gen_moves(e.bd, e.st, e.mvbuf[ply], False)
            code, = (m for m in e.mvbuf[ply, :n] if zb.move_to_uci(m) == move)
            ze.nn_push(e.bd, e.st, code, e.acc, ply, e.w1)
            assert zb.make_move(e.bd, e.st, e.undo, e.hs, code)
            board.push_uci(move)
        clocks = (0, 1, 32, 99, 100, 212)
        ply, width = int(e.st[zb.ST_PLY]), e.w1.shape[1]
        # A TT hit may have metadata but no materialized neural accumulators.
        assert not e.acc[ply, :, width].any()
        lazy_acc = e.acc.copy()
        before = finish(e.bd, e.st, e.acc, ply, width, 0)
        actual = check([board], clocks, refresh=False)
        assert before == finish(e.bd, e.st, e.acc, ply, width, 0)
        pre_fade = ze.evaluate_pre_fade(e.bd, e.st, e.acc, ply, e.w1, e.w2)
        for clock, expected in zip(clocks, actual, strict=True):
            e.st[zb.ST_HALF] = clock
            assert finish(e.bd, e.st, lazy_acc, ply, width, pre_fade) == expected
            checked += 1
        assert actual == check([board], clocks)
        examples[name] = dict(values=actual, mop_up=before)
    assert examples["queen_mopup"]["mop_up"] < 0 < examples["black_queen_mopup"]["mop_up"]
    assert all(examples[name]["mop_up"] != 0 for name in ("bishop_knight_dark", "bishop_knight_light"))
    for pre_fade in (-34000, 34000):
        for clock in (0, 99, 212):
            e.st[zb.ST_HALF] = clock
            faded = pre_fade - pre_fade * clock // 212 + examples["castle"]["mop_up"]
            assert finish(e.bd, e.st, e.acc, 0, e.w1.shape[1], pre_fade) == max(-20000, min(20000, faded))
    emit(case="evaluation_parity", history_boards=len(fens), history_evaluations=history_checked,
         compared_scores=checked, synthetic_clamp_checks=6,
         pre_fade_min=pre_min, pre_fade_max=pre_max, examples=examples)


def verify_fixtures(scratch, cross_clock):
    import agent
    import zboard as zb
    import zeval as ze
    import zsearch as zs
    from numba import njit

    original = (scratch / "published/tt_draw_context.py").read_text(encoding="utf-8")
    original = replace(original, "probe.seed(1, marker, flag, marker)",
                       "probe.seed(1, marker, flag, zs.TT_STATIC_NONE)")
    original = replace(original, "probe.seed(32, marker, flag, marker)",
                       "probe.seed(32, marker, flag, zs.TT_STATIC_NONE)")
    original = replace(original, "probe.seed(clock, 0, 0, 9000)",
                       "probe.seed(clock, 0, 0, pre_fade)")
    original = replace(original, "        for clock in (1, 99):",
                       "        pre_fade = actual_pre_fade(probe)\n"
                       "        for clock in (1, 99):")
    original = replace(original, "assert warm == (9000 if clock == 99 else cold), (phase, clock)",
                       "assert warm == cold, (phase, clock)")
    original = replace(original, "probe.seed(5, 321, zs.TT_EXACT, zs.EVAL_NONE)",
                       "probe.seed(5, 321, zs.TT_EXACT, zs.TT_STATIC_NONE)")
    original = replace(original, 'zs.TT_EXACT, marker, probe.legal_move_code("b1b2")',
                       'zs.TT_EXACT, zs.TT_STATIC_NONE, probe.legal_move_code("b1b2")')

    def actual_pre_fade(probe):
        e = probe.e
        return ze.evaluate_pre_fade(e.bd, e.st, e.acc, int(e.st[zb.ST_PLY]), e.w1, e.w2)

    fixture = dict(__name__="tt_draw_context", actual_pre_fade=actual_pre_fade)
    exec(compile(original, "testing/tt_draw_context.py", "exec"), fixture)
    probe = fixture["Probe"](agent.ENGINE, zb, ze, zs)
    fixture["clock_cases"](probe, True)
    fixture["synthetic_cases"](probe, True)
    fixture["roles"](probe)
    fixture["repetition_cases"](probe, False)

    for raw in (-40000, -32769, -32768, -32767, -32001, 0, 32767, 32768, 40000):
        probe.position(fixture["CLOCK_FEN"].format(0), tree=("g3h3",))
        probe.seed(1, 0, 0, raw)
        stored = probe.entry()["raw"]
        assert stored == (raw if -32767 <= raw <= 32767 else zs.TT_STATIC_NONE)
        emit(case="packed_range", input=raw, stored=stored)

    finish = njit(ze.finish_evaluation.py_func)
    for depth in (None, 1):
        for raw in (9000, 40000, -40000):
            probe.position(fixture["CLOCK_FEN"].format(0), tree=("g3h3",))
            probe.seed(1, 0, 0, raw)
            probe.position(fixture["CLOCK_FEN"].format(98), tree=("g3h3",), cold=False)
            e = probe.e
            use_hit = cross_clock and raw == 9000
            pre_fade = raw if use_hit else actual_pre_fade(probe)
            expected = finish(e.bd, e.st, e.acc, int(e.st[zb.ST_PLY]), e.w1.shape[1], pre_fade)
            beta = expected if depth is None else expected - zs.RFP_MARGIN * depth
            window = (beta - 1, beta)
            warm = probe.score(depth, window)
            assert warm == expected, (depth, raw, warm, expected)
            assert bool(e.sinfo[zs.SI_CROSS_CLOCK_HITS]) == use_hit
            assert bool(e.sinfo[zs.SI_PRE_FADE_CALLS]) != use_hit
            emit(case="seeded_pre_fade", depth=depth, input=raw, fill_half=1, probe_half=99,
                 score=warm, expected=expected, cross_hit=use_hit)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "parity", "fixtures", "worker"))
    parser.add_argument("scratch", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--arm", choices=ARMS, default=ARMS[1])
    parser.add_argument("--cpu", type=int, choices=(0, 2, 4, 6, 8, 10))
    parser.add_argument("--depth", type=int, choices=(12, 18), default=12)
    args = parser.parse_args()
    scratch, out = args.scratch.resolve(), args.out.resolve()
    for name in tuple(os.environ):
        if name.upper().startswith("SAGE_"):
            del os.environ[name]
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    if args.mode == "prepare":
        prepare(scratch, out)
        return
    if args.cpu is not None:
        sys.path.insert(0, str(STUDY))
        from longer_trial import pin_cpu

        pin_cpu(args.cpu)
    directory = scratch / args.arm
    expected = json.loads((out / "manifest.json").read_bytes())[args.arm]
    for name, sha256 in expected.items():
        assert digest(directory / name) == sha256
    if args.mode == "worker":
        loss_probe.ARMS = dict.fromkeys(ARMS, True)
        loss_probe.COUNTERS = COUNTERS
        loss_probe.worker(directory, out, args.arm, args.depth, args.depth == 18)
        return
    sys.path.insert(0, str(directory))
    emit(arm=args.arm, mode=args.mode, sources=expected)
    if args.mode == "parity":
        verify_parity(scratch, out)
    else:
        verify_fixtures(scratch, args.arm == ARMS[1])


if __name__ == "__main__":
    main()
