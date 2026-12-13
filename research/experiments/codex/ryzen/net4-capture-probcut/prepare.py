"""Create a single-capture, two-stage ProbCut on the frozen Net 4 build."""

import difflib
from pathlib import Path
import shutil
import sys

from screen import ROOT, read, sha, write


ANCHOR = "    score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move)\n"
BLOCK = """
    # Test the highest-ranked credible capture with a wider margin before committing to the full node.
    prob_beta = beta + 235
    if (not pv_node and not is_root and not incheck and excluded == 0 and 5 <= depth <= 9
            and -MATE_BOUND < beta and prob_beta < MATE_BOUND
            and not (tt_hit and tt_depth >= depth - 3 and tt_flag != TT_LOWER and tt_score < prob_beta)):
        capture = np.int32(0)
        capture_score = SC_GOOD_CAP - 1
        required_gain = max(0, prob_beta - static_eval)
        for j in range(n):
            move = mv[j]
            if sc[j] > capture_score and (move & F_CAPTURE) and (move & M_PROMO) == 0:
                if see_ge(bd, move, required_gain, sbuf):
                    capture = move
                    capture_score = sc[j]
        if capture:
            if mode >= 1:
                nn_push(bd, st, capture, acc, ply, w1)
            capture_pt = bd[capture & M_FROM] * 120 + ((capture & M_TO) >> 7)
            if make_move(bd, st, undo, hs, capture):
                saved_pt = ss[row, SS_PT]
                ss[row, SS_PT] = capture_pt
                ss[row + 1, SS_DEXT] = ss[row, SS_DEXT]
                result = -qsearch(bd, st, undo, hs, mvbuf, scbuf, -prob_beta, 1 - prob_beta,
                                  sinfo, tinfo, tt, caphist, sbuf, corr, mode, tbl_mg, tbl_eg, acc, w1, w2, b2)
                if not sinfo[SI_STOP] and result >= prob_beta:
                    result = -negamax(bd, st, undo, hs, mvbuf, scbuf, depth - 4, -prob_beta, 1 - prob_beta,
                                      sinfo, tinfo, tt, killers, history, cont, caphist, counter, ss, sbuf, corr,
                                      mode, tbl_mg, tbl_eg, acc, w1, w2, b2, yes, not cut_node)
                unmake_move(bd, st, undo, capture)
                ss[row, SS_PT] = saved_pt
                if sinfo[SI_STOP]:
                    return 0
                if result >= prob_beta:
                    return beta
"""


def replace(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


def prepare(prior):
    plan = read(prior / "plan.json")
    assert sha(ROOT / "cases.json") == plan["cases_sha256"]
    reference = plan["engines"]["pin"]
    old = prior / "engines/pin"
    (ROOT / "raw").mkdir()
    for arm in ("pin", "candidate", "probe"):
        dest = ROOT / "engines" / arm
        dest.mkdir(parents=True)
        for name, digest in reference.items():
            assert sha(old / name) == digest
            shutil.copyfile(old / name, dest / name)

    original = (old / "zsearch.py").read_text(encoding="utf-8")
    candidate = replace(original, ANCHOR, ANCHOR + BLOCK)
    probe = replace(candidate, "SI_SIZE = 12\n", "SI_PC_TRIES, SI_PC_QPASSED, SI_PC_CUTS = range(12, 15)\nSI_SIZE = 15\n")
    probe = replace(probe, "            if make_move(bd, st, undo, hs, capture):\n",
                    "            if make_move(bd, st, undo, hs, capture):\n                sinfo[SI_PC_TRIES] += 1\n")
    probe = replace(probe, "                if not sinfo[SI_STOP] and result >= prob_beta:\n",
                    "                if not sinfo[SI_STOP] and result >= prob_beta:\n                    sinfo[SI_PC_QPASSED] += 1\n")
    probe = replace(probe, "                if result >= prob_beta:\n                    return beta\n",
                    "                if result >= prob_beta:\n                    sinfo[SI_PC_CUTS] += 1\n                    return beta\n")
    for arm, content in (("candidate", candidate), ("probe", probe)):
        (ROOT / "engines" / arm / "zsearch.py").write_text(content, encoding="utf-8", newline="\n")
        patch = difflib.unified_diff(original.splitlines(keepends=True), content.splitlines(keepends=True),
                                     "a/sage_epyc/zsearch.py", "b/sage_epyc/zsearch.py")
        (ROOT / f"{arm}.patch").write_text("".join(patch), encoding="utf-8", newline="\n")
    plan.update(reference_plan_sha256=sha(prior / "plan.json"),
                runner_sha256=sha(ROOT / "screen.py"), prepare_sha256=sha(Path(__file__)),
                summary_sha256=sha(ROOT / "summarize.py"),
                engines={arm: {name: sha(ROOT / "engines" / arm / name) for name in reference}
                         for arm in ("pin", "candidate", "probe")},
                candidate="Single SEE-qualified non-promotion capture, depth 5–9 non-PV nodes, beta +235 cp. "
                          "Quiescence then depth minus four child confirmation. No parent TT store.",
                advance="Exact instrumented parity and no deadline overrun above 50ms. At least 3% median depth-14 "
                        "node reduction, no more than one repeatable >=30cp regression, and nonnegative meaningful "
                        "move-grade balance in each repeat. Require an independent clocked match for strength.",
                cases="The same previously frozen 36 position loss and routine-control screen.")
    write("plan.json", plan)
    print("Frozen plan", sha(ROOT / "plan.json"), flush=True)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve())
