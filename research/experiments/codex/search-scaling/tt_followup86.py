"""Check whether game 86's two TT entries explain its matched-window difference."""

import argparse
from contextlib import redirect_stdout
import io
from pathlib import Path
import time

from force_root import substitute
from matched_state import ARRAYS, engine_for
from probe import choices, digest, read, write
from trace_reply import prepare as prepare_trace
from tt_provenance import CASES


ACTUAL = {"ordinary": (19, -30, -29, False), "isolated": (18, -55, -5, False)}
SNAPSHOT = None


def capture86(depth, alpha, beta, cut, *arrays):
    global SNAPSHOT
    if SNAPSHOT is None:
        return
    expected, state = SNAPSHOT
    if (depth, alpha, beta, cut) == expected:
        assert not state
        state.update((name, array.copy()) for name, array in zip(ARRAYS, arrays, strict=True))


def prepare(source, scratch, study):
    prepare_trace(source, scratch, study / "raw")
    path = scratch / "zsearch.py"
    code = path.read_text(encoding="utf-8")
    code = substitute(code, "import numpy as np\n", "import numpy as np\nfrom tt_followup86 import capture86\n")
    code = substitute(code, "SI_SIZE = SI_TRACE_ORDER + 1", "SI_SKIP_SINGULAR = SI_TRACE_ORDER + 1\nSI_SIZE = SI_SKIP_SINGULAR + 1")
    code = substitute(code, "    traced = on_trace(hs, hl, ply, sinfo)\n",
                      """    traced = on_trace(hs, hl, ply, sinfo)
    if traced and ply == 4 and excluded == 0:
        with objmode():
            capture86(depth, alpha, beta, cut_node, """ + ", ".join(ARRAYS) + """)
""")
    code = substitute(code, "    tt_ext = 0\n", "    se_ok = se_ok and key != sinfo[SI_SKIP_SINGULAR]\n    tt_ext = 0\n")
    path.write_text(code, encoding="utf-8", newline="\n")


def compare(scratch, study, out):
    import tt_followup86 as callbacks

    engine = engine_for(scratch, 0)
    import chess
    import numpy as np
    import zboard as zb
    import zsearch as zs

    raw = study / "raw"
    index = 20
    case = read(raw / "cases.json")[index]
    assert case["game"] == 86
    line, plies = CASES[index]
    board = chess.Board(case["fen"])
    keys = []
    for move in line:
        board.push_uci(move)
        zb.set_fen(engine.bd, engine.st, board.fen(en_passant="fen"))
        keys.append(int(zb.compute_hash(engine.bd, engine.st)))
    watched = [keys[ply - 1] for ply in plies]
    slots = [2 * (key & zs.TT_MASK) for key in watched]
    ordinary = choices(raw)["net4"][index]["iterations"]
    forced, = [row for path in raw.glob("forced-net4-*.json") for row in read(path)["results"] if row["case"] == index]
    expected = {"ordinary": ordinary, "isolated": forced["forced"][line[0]]}
    state = {arm: {} for arm in ACTUAL}
    for arm in ACTUAL:
        engine.new_game()
        engine.sinfo[:] = 0
        engine.last_move = 0
        callbacks.SNAPSHOT = ACTUAL[arm], state[arm]
        with redirect_stdout(io.StringIO()):
            engine.search(case["fen"], 60000, 60000, max_depth=18, allow_rescue=False,
                          trace_move=line[0], trace_keys=tuple(keys), force_root=line[0] if arm == "isolated" else "")
        assert not engine.last_info["stats"]["stop"]
        assert [{k: v for k, v in row.items() if k != "ms"} for row in engine.last_info["iterations"]] == expected[arm]
    callbacks.SNAPSHOT = None
    a, b = state.values()
    ply = int(a["st"][zb.ST_PLY])
    assert ply == 4 and np.array_equal(a["bd"], b["bd"]) and np.array_equal(a["st"], b["st"])
    live = int(a["st"][zb.ST_HISTLEN]) + ply + 1
    assert np.array_equal(a["hs"][:live], b["hs"][:live])
    initial = {arm: [[int(x) for x in s["tt"][i:i+2]] for i in slots] for arm, s in state.items()}

    def run(arm, depth, alpha, beta, cut=False, swap=(), skip_singular=0):
        a = {name: array.copy() for name, array in state[arm].items()}
        donor = state["isolated" if arm == "ordinary" else "ordinary"]
        for item in swap:
            if item == "tt":
                a["tt"][:] = donor["tt"]
            else:
                i = slots[item]
                a["tt"][i:i+2] = donor["tt"][i:i+2]
        sinfo = a["sinfo"]
        for index in (zs.SI_NODES, zs.SI_STOP, zs.SI_CHECK, zs.SI_TRACE_ID):
            sinfo[index] = 0
        sinfo[zs.SI_SKIP_SINGULAR] = skip_singular
        a["tinfo"][0] = time.perf_counter() + 30
        stream = io.StringIO()
        with redirect_stdout(stream):
            score = zs.negamax(a["bd"], a["st"], a["undo"], a["hs"], a["mvbuf"], a["scbuf"], depth, alpha, beta,
                               sinfo, a["tinfo"], a["tt"], a["killers"], a["history"], a["cont"], a["caphist"],
                               a["counter"], a["ss"], a["sbuf"], a["corr"], engine.mode, engine.tbl_mg,
                               engine.tbl_eg, a["acc"], engine.w1, engine.w2, engine.b2, True, cut)
        assert not sinfo[zs.SI_STOP] and np.array_equal(a["st"], state[arm]["st"])
        return dict(arm=arm, depth=depth, window=(alpha, beta), cut=cut, swap=swap, skip_singular=skip_singular,
                    score=int(score), nodes=int(sinfo[zs.SI_NODES]), trace=stream.getvalue().splitlines())

    actual = [run(arm, *params) for arm, params in ACTUAL.items()]
    assert [r["score"] for r in actual] == [-33, -30], actual
    matrix = [run(arm, 18, alpha, beta, swap=swap)
              for arm in ACTUAL for alpha, beta in ((-55, -5), (-30, -29))
              for swap in ((), (0,), (1,), (0, 1), ("tt",))]
    singular = [run("ordinary", 18, -55, -5, swap=(0, 1), skip_singular=key) for key in watched]
    write(out, dict(game=86, fen=case["fen"], line=line, keys=keys, watched=watched, initial=initial, actual=actual,
                    matrix=matrix, singular=singular, iterations=expected,
                    source={name: digest(scratch / name) for name in ("zsearch.py", "zengine.py", "weights.npz")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("study", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    source, scratch, study, out = (p.resolve() for p in (args.source, args.scratch, args.study, args.out))
    prepare(source, scratch, study)
    compare(scratch, study, out)
