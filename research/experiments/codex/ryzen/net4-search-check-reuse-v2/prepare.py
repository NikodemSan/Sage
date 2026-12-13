"""Freeze the reuse of a known child check result against the archived speed build."""

import difflib
from pathlib import Path
import shutil
import sys

from bench import CPUS, DEPTH, HARD_MS, ROOT, read, sha, write


def replace(source, old, new, count=1):
    assert source.count(old) == count, old
    return source.replace(old, new)


def search_patch(source):
    source = replace(source,
                     "int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int16[:, ::1], float64[::1], int32))\ndef qsearch(",
                     "int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int16[:, ::1], float64[::1], int32, int64))\ndef qsearch(")
    source = replace(source, "            mode, tbl_mg, tbl_eg, acc, w1, w2, b2):\n    sinfo[SI_NODES]",
                     "            mode, tbl_mg, tbl_eg, acc, w1, w2, b2, check_hint):\n    sinfo[SI_NODES]")
    source = replace(source, "float64[::1], int32, boolean, boolean))\ndef negamax(",
                     "float64[::1], int32, boolean, boolean, int64))\ndef negamax(")
    source = replace(source, "w1, w2, b2, can_null, cut_node):", "w1, w2, b2, can_null, cut_node, check_hint):")
    source = replace(source,
                     "    ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]\n    incheck = attacked(bd, ksq, side ^ 1)\n",
                     "    if check_hint < 0:\n"
                     "        ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]\n"
                     "        incheck = attacked(bd, ksq, side ^ 1)\n"
                     "    else:\n"
                     "        incheck = check_hint != 0\n", count=2)
    source = replace(source, "            if attacked(bd, k, side ^ 1) and not has_legal_move(bd, st, undo, hs, mvbuf[ply]):",
                     "            checked = attacked(bd, k, side ^ 1) if check_hint < 0 else check_hint != 0\n"
                     "            if checked and not has_legal_move(bd, st, undo, hs, mvbuf[ply]):")
    source = replace(source, "    fut_base = stand + QS_FUTILITY\n",
                     "    fut_base = stand + QS_FUTILITY\n"
                     "    # Keep the recursive argument an integer rather than a literal specialization.\n"
                     "    unknown_check = -1 if ply >= 0 else 0\n")
    source = replace(source, "                         mode, tbl_mg, tbl_eg, acc, w1, w2, b2)\n        unmake_move",
                     "                         mode, tbl_mg, tbl_eg, acc, w1, w2, b2, unknown_check)\n        unmake_move")
    source = replace(source, "                       mode, tbl_mg, tbl_eg, acc, w1, w2, b2)\n\n    sinfo",
                     "                       mode, tbl_mg, tbl_eg, acc, w1, w2, b2, int(incheck))\n\n    sinfo")
    source = replace(source, "        a_cut = no\n        if aux == 1:", "        a_cut = no\n        a_check = int(incheck)\n        if aux == 1:")
    source = replace(source, "            make_null(bd, st, undo, hs)\n", "            make_null(bd, st, undo, hs)\n            a_check = -1\n")
    source = replace(source, "mode, tbl_mg, tbl_eg, acc, w1, w2, b2, no, a_cut)", "mode, tbl_mg, tbl_eg, acc, w1, w2, b2, no, a_cut, a_check)")
    source = replace(source, "mode, tbl_mg, tbl_eg, acc, w1, w2, b2, yes, c_cut)", "mode, tbl_mg, tbl_eg, acc, w1, w2, b2, yes, c_cut, int(gives_check))")
    return source


def driver_patch(source):
    source = replace(source, "        iterations=[]\n        while depth",
                     "        iterations=[]\n        root_check = int(zb.in_check(self.bd, self.st))\n        while depth")
    return replace(source, "self.acc, self.w1, self.w2, self.b2, True, False)",
                   "self.acc, self.w1, self.w2, self.b2, True, False, root_check)")


def prepare(occupancy):
    manifest = occupancy / "evidence/plan.json"
    old = occupancy / "engines/combined"
    reference = {name: digest for name, digest in read(manifest)["files"]["combined"].items()
                 if Path(name).suffix in (".py", ".npz")}
    (ROOT / "raw").mkdir()
    for arm in ("pin", "candidate"):
        dest = ROOT / "engines" / arm
        dest.mkdir(parents=True)
        for name, digest in reference.items():
            assert sha(old / name) == digest
            shutil.copyfile(old / name, dest / name)

    diff = []
    for filename, patcher in (("zsearch.py", search_patch), ("zengine.py", driver_patch)):
        before = (old / filename).read_text(encoding="utf-8")
        after = patcher(before)
        (ROOT / "engines" / "candidate" / filename).write_text(after, encoding="utf-8", newline="\n")
        diff.extend(difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                        f"a/sage_epyc/{filename}", f"b/sage_epyc/{filename}"))
    (ROOT / "candidate.patch").write_text("".join(diff), encoding="utf-8", newline="\n")
    write("plan.json", dict(
        reference_manifest_sha256=sha(manifest), reference="Net 4 incremental pawn key and occupancy masks",
        source="5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38", weights_sha256=reference["weights.npz"],
        cpus=CPUS, tt_mib=128, fixed_depth=DEPTH, hard_ms=HARD_MS, soft_ms=HARD_MS * 10, allow_rescue=False,
        runner_sha256=sha(ROOT / "bench.py"), patch_sha256=sha(ROOT / "candidate.patch"),
        fixed_cases_sha256=sha(ROOT / "fixed-cases.json"), timed_cases_sha256=sha(ROOT / "timed-cases.json"),
        repeats={"fixed": 2, "timed": 1}, history_prime_last_own_turns=3, prime_depth=8,
        engines={arm: {name: sha(ROOT / "engines" / arm / name) for name in reference}
                 for arm in ("pin", "candidate")},
        advance="Exact move, score and work at all shared completed iterations, equal-length fixed-depth "
                "trajectories, at least 2% median fixed-depth elapsed gain per repeat and at least "
                "2% paired median extra nodes at equal time. Inspect any different timed moves."))
    print(sha(ROOT / "plan.json"))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve())
