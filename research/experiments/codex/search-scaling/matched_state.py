"""Capture Game 283's Be7+ child and replay matched depth, windows and state."""

import argparse
import contextlib
import hashlib
import io
import os
from pathlib import Path
import sys
import time

from force_root import substitute
from probe import choices, digest, pin, read, write
from trace_reply import EVENTS, prepare as prepare_trace


ARRAYS = ("bd", "st", "undo", "hs", "mvbuf", "scbuf", "sinfo", "tinfo", "tt", "killers",
          "history", "cont", "caphist", "counter", "ss", "sbuf", "corr", "acc")
HISTORY = ("killers", "history", "cont", "caphist", "counter")
PATH = ("e1e5", "c6e5", "c4f4", "h6f7", "g5e7")
WINDOWS = {"narrow": (174, 175), "wide": (-25, 25)}
CAPTURE_DIR = None
CAPTURE_ARM = None
CAPTURE_ROWS = []


def capture(depth, alpha, beta, can_null, cut, *arrays):
    import numpy as np

    if CAPTURE_DIR is None:
        return
    expected = {"ordinary": (15, 174, 175), "isolated": (18, -25, 25)}
    if (depth, alpha, beta) != expected[CAPTURE_ARM]:
        return
    assert not CAPTURE_ROWS, (CAPTURE_ARM, depth, alpha, beta)
    filename = f"{CAPTURE_ARM}.npz"
    np.savez(CAPTURE_DIR / filename, **dict(zip(ARRAYS, arrays, strict=True)))
    CAPTURE_ROWS.append(dict(arm=CAPTURE_ARM, depth=depth, alpha=alpha, beta=beta,
                             can_null=bool(can_null), cut=bool(cut), file=filename))


def prepare(source, scratch, evidence):
    prepare_trace(source, scratch, evidence, intervention=True)
    path = scratch / "zsearch.py"
    text = substitute(path.read_text(encoding="utf-8"), "import numpy as np\n",
                      "import numpy as np\nfrom matched_state import capture\n")
    args = ", ".join(ARRAYS)
    text = substitute(text, "    traced = on_trace(hs, hl, ply, sinfo)\n", f"""    traced = on_trace(hs, hl, ply, sinfo)
    if traced and ply == 5 and excluded == 0:
        with objmode():
            capture(depth, alpha, beta, can_null, cut_node, {args})
""")
    path.write_text(text, encoding="utf-8", newline="\n")


def engine_for(scratch, cpu):
    pin(cpu)
    for name in tuple(os.environ):
        if name.upper().startswith("SAGE_"):
            del os.environ[name]
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path.insert(0, str(scratch))
    from agent import ENGINE

    return ENGINE


def capture_states(scratch, evidence, out, trace_evidence):
    import matched_state as callbacks

    engine = engine_for(scratch, 0)
    import chess
    import zboard

    index = 16
    case = read(evidence / "cases.json")[index]
    assert case["game"] == 283
    board = chess.Board(case["fen"])
    keys = []
    for move in PATH:
        board.push_uci(move)
        zboard.set_fen(engine.bd, engine.st, board.fen(en_passant="fen"))
        keys.append(int(zboard.compute_hash(engine.bd, engine.st)))
    parent = board.copy()
    parent.pop()
    zboard.set_fen(engine.bd, engine.st, parent.fen(en_passant="fen"))
    count = zboard.gen_moves(engine.bd, engine.st, engine.mvbuf[0], False)
    order, = (m for m in engine.mvbuf[0, :count] if zboard.move_to_uci(m) == PATH[-1])

    manifest = dict(board=board.fen(), path=PATH, captures={},
                    sources={name: digest(scratch / name) for name in ("zsearch.py", "zengine.py", "weights.npz")})
    for arm in ("ordinary", "isolated"):
        engine.new_game()
        engine.sinfo[:] = 0
        engine.last_move = 0
        callbacks.CAPTURE_DIR, callbacks.CAPTURE_ARM, callbacks.CAPTURE_ROWS = out, arm, []
        settings = dict(trace_lmr=2, trace_order=order) if arm == "ordinary" else dict(force_root=PATH[0])
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            engine.search(case["fen"], 60000, 60000, max_depth=18, allow_rescue=False, trace_move=PATH[0],
                          trace_keys=tuple(keys), **settings)
        observed = [{k: v for k, v in row.items() if k != "ms"} for row in engine.last_info["iterations"]]
        if arm == "ordinary":
            ref = read(trace_evidence / "knight-probe-16-full-depth-and-order.json")["variants"]["full-depth-and-order"]
            assert observed == ref["iterations"]
        else:
            row, = [r for file in evidence.glob("forced-net4-*.json") for r in read(file)["results"] if r["case"] == index]
            assert observed == row["forced"][PATH[0]]
        cap, = callbacks.CAPTURE_ROWS
        manifest["captures"][arm] = dict(**cap, iterations=observed)
    write(out / "capture.json", manifest)


def state_arrays(out, arm):
    import numpy as np

    path = out / read(out / "capture.json")["captures"][arm]["file"]
    with np.load(path, allow_pickle=False) as data:
        return {name: data[name] for name in ARRAYS}


def prepare_audit(source, scratch):
    import shutil

    shutil.copytree(source, scratch)
    path = scratch / "zsearch.py"
    text = substitute(path.read_text(encoding="utf-8"), "SI_SIZE = SI_TRACE_ORDER + 1", """SI_AUDIT_COUNT = SI_TRACE_ORDER + 1
SI_AUDIT_SKIP_SE = SI_AUDIT_COUNT + 1
SI_AUDIT_DATA = SI_AUDIT_SKIP_SE + 1
AUDIT_FIELDS = 8
AUDIT_CAPACITY = 30000
SI_SIZE = SI_AUDIT_DATA + AUDIT_FIELDS * AUDIT_CAPACITY


@njit(cache=False, inline='always')
def audit_probe(sinfo, tt, key, idx, ply, depth, alpha, beta):
    n = sinfo[SI_AUDIT_COUNT]
    if n >= 0 and n < AUDIT_CAPACITY:
        offset = SI_AUDIT_DATA + n * AUDIT_FIELDS
        sinfo[offset] = key
        sinfo[offset + 1] = ply
        sinfo[offset + 2] = depth
        sinfo[offset + 3] = alpha
        sinfo[offset + 4] = beta
        sinfo[offset + 5] = tt[2 * idx]
        sinfo[offset + 6] = tt[2 * idx + 1]
        sinfo[offset + 7] = idx
        sinfo[SI_AUDIT_COUNT] = n + 1
""")
    for old, depth in (("    tt_hit = tt_match(tt, idx, key)\n", "0"),
                       ("    if excluded == 0 and tt_match(tt, idx, key):\n", "depth")):
        text = substitute(text, old, f"    audit_probe(sinfo, tt, key, idx, ply, {depth}, alpha, beta)\n" + old)
    text = substitute(text, "    aux = 1 if do_null else (3 if se_ok else 0)\n",
                      "    se_ok = se_ok and key != sinfo[SI_AUDIT_SKIP_SE]\n"
                      "    aux = 1 if do_null else (3 if se_ok else 0)\n")
    path.write_text(text, encoding="utf-8", newline="\n")


def replay(scratch, out, localize=False):
    engine = engine_for(scratch, 2)
    import numpy as np
    import zboard as zb
    import zsearch as zs

    states = {arm: state_arrays(out, arm) for arm in ("ordinary", "isolated")}
    manifest = read(out / "capture.json")
    left, right = states.values()
    ply = int(left["st"][zb.ST_PLY])
    length = int(left["st"][zb.ST_HISTLEN]) + ply + 1
    assert ply == len(PATH) and np.array_equal(left["bd"], right["bd"]) and np.array_equal(left["st"], right["st"])
    assert np.array_equal(left["hs"][:length], right["hs"][:length])
    key = int(left["hs"][length - 1])
    extension = ()
    if localize:
        import chess

        board = chess.Board(manifest["board"])
        position, status, *_ = zb.new_state()
        moves = []
        for move in ("f8g8", "g6f7", "e5f7"):
            board.push_uci(move)
            zb.set_fen(position, status, board.fen(en_passant="fen"))
            moves.append(int(zb.compute_hash(position, status)))
        extension = tuple(moves)

    def trial(base, depth, window, can_null, cut, donors=(), trace=False, slots=(), audit=False, patches=(), skip_se=0):
        a = {name: array.copy() for name, array in states[base].items()}
        for name, donor in donors:
            if name == "slot":
                slot = 2 * (key & zs.TT_MASK)
                a["tt"][slot:slot + 2] = states[donor]["tt"][slot:slot + 2]
            elif donor == "zero":
                a[name][:] = 0
            else:
                a[name][:] = states[donor][name]
        for slot in slots:
            a["tt"][2 * slot:2 * slot + 2] = right["tt"][2 * slot:2 * slot + 2]
        for slot, contents in patches:
            a["tt"][2 * slot:2 * slot + 2] = contents
        sinfo = a["sinfo"]
        if localize:
            sinfo = np.pad(sinfo, (0, zs.SI_SIZE - sinfo.size))
            sinfo[zs.SI_AUDIT_COUNT] = 0 if audit else -1
            sinfo[zs.SI_AUDIT_SKIP_SE] = skip_se
        sinfo[zs.SI_NODES] = 0
        sinfo[zs.SI_STOP] = 0
        sinfo[zs.SI_CHECK] = 0
        sinfo[zs.SI_TRACE_ITER] = 18 if trace else 0
        sinfo[zs.SI_TRACE_ID] = 0
        sinfo[zs.SI_TRACE_TT] = -1
        sinfo[zs.SI_TRACE_LMR] = -1
        sinfo[zs.SI_TRACE_ORDER] = 0
        if extension:
            start = zs.SI_TRACE_KEYS + len(PATH)
            sinfo[start:start + len(extension)] = extension
            sinfo[zs.SI_TRACE_LEN] = len(PATH) + len(extension)
        a["tinfo"][0] = time.perf_counter() + 60
        alpha, beta = window
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            score = zs.negamax(a["bd"], a["st"], a["undo"], a["hs"], a["mvbuf"], a["scbuf"], depth, alpha, beta,
                               sinfo, a["tinfo"], a["tt"], a["killers"], a["history"], a["cont"], a["caphist"],
                               a["counter"], a["ss"], a["sbuf"], a["corr"], engine.mode, engine.tbl_mg,
                               engine.tbl_eg, a["acc"], engine.w1, engine.w2, engine.b2, can_null, cut)
        assert not sinfo[zs.SI_STOP] and np.array_equal(a["st"], left["st"])
        rows = []
        for row in stream.getvalue().splitlines():
            event, *values = row.split()
            r = dict(zip(EVENTS[event], map(int, values), strict=True))
            for name in ("move", "tt_move", "excluded"):
                if r.get(name):
                    r[name] = zb.move_to_uci(r[name])
            rows.append(dict(event=event, **r))
        result = dict(base=base, depth=depth, window=window, can_null=can_null, cut=cut, donors=list(donors),
                      score=score, nodes=int(sinfo[zs.SI_NODES]), trace=rows)
        if audit:
            count = int(sinfo[zs.SI_AUDIT_COUNT])
            assert count < zs.AUDIT_CAPACITY
            result["audit"] = sinfo[zs.SI_AUDIT_DATA:zs.SI_AUDIT_DATA + count * zs.AUDIT_FIELDS].reshape(-1, zs.AUDIT_FIELDS)
        return result

    if localize:
        analyze_slots(scratch, out, states, trial)
        return

    actual = []
    for arm, meta in manifest["captures"].items():
        actual.append(trial(arm, meta["depth"], (meta["alpha"], meta["beta"]), meta["can_null"], meta["cut"], trace=True))
    # Signs are from Black's perspective at the position after Be7+.
    assert [r["score"] for r in actual] == [0, 175], actual
    matrix = [trial(arm, depth, window, True, cut, trace=True)
              for depth in (15, 18) for cut in (False, True) for window in WINDOWS.values() for arm in states]
    arms = []
    for base, donor in (("ordinary", "isolated"), ("isolated", "ordinary")):
        for fields in (("slot",), ("tt",), ("corr",), HISTORY, ("ss",), ("tt", "corr", *HISTORY),
                       ("tt", "corr", *HISTORY, "ss")):
            for key_window, window in WINDOWS.items():
                arms.append(trial(base, 18, window, True, key_window == "narrow",
                                  [(name, donor) for name in fields], trace=True))
    fingerprints = {arm: {name: hashlib.sha256(memoryview(array).cast("B")).hexdigest()
                          for name, array in data.items() if name != "tinfo"} for arm, data in states.items()}
    write(out / "matched.json", dict(capture=manifest, fingerprints=fingerprints, actual=actual, matrix=matrix, swaps=arms))


def analyze_slots(scratch, out, states, trial):
    import numpy as np
    import zboard as zb

    def run(slots=(), audit=False, donor=False):
        return trial("ordinary", 18, WINDOWS["wide"], True, False, [("tt", "isolated")] if donor else (),
                     slots=slots, audit=audit, trace=audit)

    base, full = run(audit=True), run(audit=True, donor=True)
    assert (base["score"], base["nodes"], full["score"], full["nodes"]) == (61, 1182, 0, 4816)
    left, right = (states[arm]["tt"].reshape(-1, 2) for arm in ("ordinary", "isolated"))
    visited = np.unique(full["audit"][:, -1])
    differing = tuple(map(int, visited[np.any(left[visited] != right[visited], axis=1)]))
    restricted = run(differing)
    assert (restricted["score"], restricted["nodes"]) == (0, 4816)

    remaining = differing
    granularity = 2
    tested = 0
    while remaining:
        width = (len(remaining) + granularity - 1) // granularity
        for start in range(0, len(remaining), width):
            candidate = remaining[:start] + remaining[start + width:]
            tested += 1
            if run(candidate)["score"] == 0:
                remaining = candidate
                granularity = max(2, granularity - 1)
                break
        else:
            if granularity >= len(remaining):
                break
            granularity = min(len(remaining), granularity * 2)
    minimal = run(remaining, audit=True)
    assert minimal["score"] == 0

    def decode(entry):
        key, data = map(int, entry)
        raw = ((key & 0xFFFF) ^ 0x8000) - 0x8000
        move = data & 0x1FFFFF
        return dict(key_high=key & ~0xFFFF, raw=raw, move=zb.move_to_uci(move) if move else None,
                    score=(data >> 21 & 0xFFFF) - 32768, depth=data >> 37 & 0xFF,
                    flag=data >> 45 & 3, generation=data >> 47 & 0xFF)

    def accesses(result, slots):
        return [list(map(int, row)) for row in result["audit"] if row[-1] in slots]

    entries = [dict(slot=slot, ordinary=decode(left[slot]), isolated=decode(right[slot]),
                    without=run(tuple(item for item in remaining if item != slot))["score"],
                    alone=run((slot,))["score"])
               for slot in remaining]
    fields = dict(raw=(0, 0xFFFF), move=(1, 0x1FFFFF), bound=(1, (0xFFFF << 21) | (3 << 45)),
                  depth=(1, 0xFF << 37))
    from itertools import combinations, product

    def patched(slot, names):
        contents = [int(value) for value in left[slot]]
        for name in names:
            index, mask = fields[name]
            contents[index] = (contents[index] & ~mask) | (int(right[slot][index]) & mask)
        return slot, contents

    options = []
    for slot in remaining:
        changed = [name for name, (word, bits) in fields.items()
                   if (int(left[slot][word]) ^ int(right[slot][word])) & bits]
        options.append([names for size in range(len(changed) + 1) for names in combinations(changed, size)])
    components = []
    for selected in product(*options):
        changes = [patched(slot, names) for slot, names in zip(remaining, selected, strict=True) if names]
        result = trial("ordinary", 18, WINDOWS["wide"], True, False, patches=changes)
        components.append(dict(fields=dict(zip(remaining, selected, strict=True)), score=result["score"], nodes=result["nodes"]))

    first, downstream = 7289728, 6513273
    assert set(remaining) == {first, downstream}
    minimal_fields = [patched(first, ("depth",)), patched(downstream, ("move", "bound", "depth"))]
    disable = dict(none=0, be7=5844350628522834816, qg3=6593886198062867065)
    singular = {name: trial("ordinary", 18, WINDOWS["wide"], True, False, patches=minimal_fields, trace=True, skip_se=key)
                for name, key in disable.items()}

    write(out / "slots.json", dict(source_sha256=digest(scratch / "zsearch.py"), visited=len(visited),
                                   differing=len(differing), tested=tested, entries=entries,
                                   components=components, singular=singular,
                                   audit_columns=("key", "ply", "depth", "alpha", "beta", "tt_key", "tt_data", "slot"),
                                   base_accesses=accesses(base, remaining), full_accesses=accesses(full, remaining),
                                   minimal_accesses=accesses(minimal, remaining),
                                   base={k: v for k, v in base.items() if k != "audit"},
                                   minimal={k: v for k, v in minimal.items() if k != "audit"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("capture", "replay", "isolate"))
    parser.add_argument("source", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("study", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    source, scratch, study, out = (p.resolve() for p in (args.source, args.scratch, args.study, args.out))
    if args.mode == "capture":
        out.mkdir()
        prepare(source, scratch, study / "raw")
        capture_states(scratch, study / "raw", out, study / "reply-raw")
    elif args.mode == "replay":
        replay(scratch, out)
    else:
        prepare_audit(source, scratch)
        replay(scratch, out, localize=True)
