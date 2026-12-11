"""Recreate the pinned TT comparison engines without editing either source branch."""

import argparse
from io import BytesIO
import os
from pathlib import Path
import runpy
import shutil
import subprocess
from zipfile import ZipFile


BASE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
REPETITION = "20de47766de7f9e70ff6b63b6442323b7eb9e5bd"
OLD_PREPARE = "research/experiments/codex/qsearch-repetition/prepare_trials.py"
HERE = Path(__file__).resolve().parent


def one(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def between(source, start, end, after=""):
    begin = source.index(start, source.index(after))
    return source[begin:source.index(end, begin)]


def export(commit, dest):
    archive = subprocess.check_output(["git", "archive", "--format=zip", commit, "sage_epyc"])
    with ZipFile(BytesIO(archive)) as package:
        for name in package.namelist():
            path = Path(name)
            assert path.parts[0] == "sage_epyc" and ".." not in path.parts and not path.is_absolute()
            if name.endswith("/"):
                continue
            target = dest / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(package.read(name))


def clock_on_repetition(rep, base, clock):
    for start, end, after in (
        ("@fixed((int64, int64, int64, int64, int64))\ndef tt_pack", "@fixed((int8[::1], int64, int64))", ""),
        ("    idx = key & TT_MASK", "    mv = mvbuf[ply]", "def qsearch("),
        ("    if excluded == 0 and tt_match", "    # static evaluation", "def negamax("),
    ):
        old = between(base, start, end, after)
        # The new TT packing block adds constants immediately before its decorator.
        new_start = "TT_HALF_SHIFT" if "def tt_pack" in start else start
        rep = one(rep, old, between(clock, new_start, end, after))
    rep = one(rep, "    if st[ST_HALF] >= 100:\n", "    half = st[ST_HALF]\n    if half >= 100:\n")
    rep = one(rep, "    if not is_root:\n        half = st[ST_HALF]\n",
              "    half = st[ST_HALF]\n    if not is_root:\n")
    for call in ("0, stand, 0, TT_LOWER", "best_move, best, 0, flag", "best_move, best, depth, flag"):
        old = f"tt_store(tt, key, {call}, ply, sinfo[SI_GEN], raw)"
        rep = one(rep, old, old[:-1] + ", half)")
    return rep


RESET_CONTEXT = """@fixed(int64(int64[::1], int32[::1]))
def tt_context(hs, st):
    # An interior real node at a zeroing move has no eligible earlier position.
    # Exclude root and a synthetic null position even when its clock is zero.
    ply = st[ST_PLY]
    return int(st[ST_HALF] == 0 and ply > 0 and ply >= st[ST_REP_START])


"""
FINGERPRINT_CONTEXT = """@fixed(int64(int64[::1], int32[::1]))
def tt_context(hs, st):
    ply = st[ST_PLY]
    hl = st[ST_HISTLEN]
    start = max(ply - st[ST_HALF], -hl)
    if st[ST_REP_START]:
        start = max(start, st[ST_REP_START])
    # Node role affects how often a future branch must revisit this position.
    token = np.uint64(1 + int(ply > 0) + 2 * int(start > ply))
    for i in range(start, ply):
        # Include the root boundary as well as order and board identity. Two
        # equal boards inside the tree count differently from game history.
        token ^= np.uint64(hs[hl + i])
        token = token * np.uint64(0x9E3779B185EBCA87)
        token ^= np.uint64(i > 0)
    return np.int64(token)


"""


def history_policy(source, policy):
    reset = policy == "reset"
    context_fn = RESET_CONTEXT if reset else FINGERPRINT_CONTEXT
    signature = "@fixed((int64[::1], int64, int64, int64, int64, int64, int64, int64, int64, int64))\ndef tt_store"
    source = one(source, signature,
                 f"TT_HISTORY_POLICY = {policy!r}\n\n\n" + context_fn
                 + signature.replace("))", ", int64))"))
    source = one(source, "gen, raw_eval, half):", "gen, raw_eval, half, context):")
    if reset:
        source = one(source, "    if half >= 100:\n        return\n",
                     "    if half >= 100:\n        return\n    if context == 0:\n        flag = 0\n")
    else:
        source = one(source, "        if old_half == half and old_gen == gen",
                     "        same_context = tt[2 * TT_SIZE + idx] == context\n"
                     "        if same_context and old_half == half and old_gen == gen")
        source = one(source, "    tt[2 * idx + 1] = tt_pack(move, score, depth, flag, gen, half)\n",
                     "    tt[2 * idx + 1] = tt_pack(move, score, depth, flag, gen, half)\n"
                     "    tt[2 * TT_SIZE + idx] = context\n")

    key_line = "    key = hs[hl + ply]\n    idx = key & TT_MASK\n"
    assert source.count(key_line) == 2
    source = source.replace(key_line, "    context = tt_context(hs, st)\n" + key_line)

    old = "    if tt_hit:\n        tt_score ="
    gate = "context != 0" if reset else "tt[2 * TT_SIZE + idx] == context"
    assert source.count(old) == 2
    source = source.replace(old,
                            "    tt_eval_hit = tt_hit\n"
                            "    if tt_eval_hit:\n        raw = int(tt_raw(tt, idx))\n"
                            f"    tt_hit = tt_eval_hit and {gate}\n"
                            "    if tt_hit:\n        tt_score =")
    assert source.count("        raw = int(tt_raw(tt, idx))\n") == 4
    source = source.replace("        raw = int(tt_raw(tt, idx))\n        if tt_score", "        if tt_score")
    source = one(source, "            if not tt_hit:\n                tt_store",
                 "            if not tt_eval_hit:\n                tt_store")
    assert source.count("sinfo[SI_GEN], raw, half)") == 3
    return source.replace("sinfo[SI_GEN], raw, half)", "sinfo[SI_GEN], raw, half, context)")


def counters(source):
    names = "SI_TT_BOARD, SI_TT_MOVE, SI_TT_RAW, SI_TT_SCORE, SI_TT_CUTOFF"
    source = one(source, "SI_SIZE = 12", f"{names} = range(12, 17)\nSI_SIZE = 17")
    hits = {
        "        tt_move = int(data & 0x1FFFFF)\n":
            "        sinfo[SI_TT_BOARD] += 1\n        sinfo[SI_TT_MOVE] += tt_move != 0\n",
        "        raw = int(tt_raw(tt, idx))\n":
            "        sinfo[SI_TT_RAW] += raw != EVAL_NONE\n",
        "        tt_flag = int((data >> 45) & 0x3)\n":
            "        sinfo[SI_TT_SCORE] += tt_flag != 0\n",
    }
    for line, counter in hits.items():
        assert source.count(line) == 2, line
        source = source.replace(line, line + counter)
    cutoff = "                return tt_score\n"
    assert source.count(cutoff) == 2
    return source.replace(cutoff, "                sinfo[SI_TT_CUTOFF] += 1\n" + cutoff)


def make_benchmark(scratch):
    helper = scratch / "previous_prepare.py"
    src = subprocess.check_output(["git", "show", f"{REPETITION}:{OLD_PREPARE}"]).decode()
    helper.write_text(src, encoding="utf-8")
    runpy.run_path(str(helper))["make_benchmark"](scratch)
    bench = scratch / "bench.py"
    source = one(bench.read_text(encoding="utf-8"), "    history_fens = {}",
                 '    positions["rook-clock88"] = "8/2r3pk/1p1R3p/pP6/P7/5K1P/6P1/8 w - - 88 60"\n'
                 '    positions["rook-clock98"] = "8/2r3pk/1p1R3p/pP6/P7/5K1P/6P1/8 w - - 98 60"\n'
                 "    history_fens = {}")
    source = one(source, "'terminal_counts'", "'tt_counts'")
    bench.write_text(source, encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--counters", action="store_true")
    args = parser.parse_args()
    scratch = args.scratch.resolve()
    os.chdir(args.repo.resolve())
    scratch.mkdir(parents=True)
    export(BASE, scratch / "base")
    export(REPETITION, scratch / "repetition")
    base = (scratch / "base/sage_epyc/zsearch.py").read_text(encoding="utf-8")
    rep = (scratch / "repetition/sage_epyc/zsearch.py").read_text(encoding="utf-8")
    clock = (HERE.parents[3] / "sage_epyc/zsearch.py").read_text(encoding="utf-8")
    combined = clock_on_repetition(rep, base, clock)
    versions = {
        "base": base,
        "clock": clock,
        "repetition": rep,
        "repetition-clock": combined,
        "repetition-reset": history_policy(combined, "reset"),
        "repetition-fingerprint": history_policy(combined, "fingerprint"),
    }
    for name, source in versions.items():
        engine = scratch / name / "sage_epyc"
        if name not in ("base", "repetition"):
            origin = "base" if name == "clock" else "repetition"
            shutil.copytree(scratch / origin / "sage_epyc", engine)
        if args.counters or name not in ("base", "repetition"):
            (engine / "zsearch.py").write_text(counters(source) if args.counters else source,
                                               encoding="utf-8", newline="\n")
        if name == "repetition-fingerprint":
            driver = engine / "zengine.py"
            source = one(driver.read_text(encoding="utf-8"), "self.tt = np.zeros(2 * size",
                         "self.tt = np.zeros(3 * size")
            driver.write_text(source, encoding="utf-8", newline="\n")
    make_benchmark(scratch)


if __name__ == "__main__":
    main()
