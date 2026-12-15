"""Trace prior TT stores and separate inherited TT effects in focused replays."""

import argparse
from contextlib import redirect_stdout
import io
import itertools
from pathlib import Path
import time

from force_root import substitute
from matched_state import ARRAYS, engine_for
from probe import choices, digest, read, write
from trace_reply import prepare as prepare_trace
from tt_provenance import CASES


INPUTS = {
    86: (20, 4, {"ordinary": (19, -30, -29, True, False), "isolated": (18, -55, -5, True, False)}),
    283: (16, 5, {"ordinary": (15, 174, 175, True, True), "isolated": (18, -25, 25, True, False)}),
}
GATES = {"ordering": 1, "cutoff": 2, "singular": 4, "static": 8, "extension": 16}
INHERITED = 1 << 55
LIMIT = 1_450_000
CAPTURE = None


def snapshot(depth, alpha, beta, can_null, cut, *arrays):
    if CAPTURE is None:
        return
    expected, state = CAPTURE
    if (depth, alpha, beta, can_null, cut) == expected:
        import zsearch as zs
        assert not state
        for name, array in zip(ARRAYS, arrays, strict=True):
            if name == "sinfo":
                state[name] = array[:zs.SI_H_DATA].copy()
                length = int(array[zs.SI_H_COUNT]) * zs.H_FIELDS
                state["writes"] = array[zs.SI_H_DATA:zs.SI_H_DATA + length].copy().reshape(-1, zs.H_FIELDS)
            else:
                state[name] = array.copy()


def prepare(source, scratch, study, ply):
    prepare_trace(source, scratch, study / "raw", intervention=True)
    path = scratch / "zsearch.py"
    code = path.read_text(encoding="utf-8")
    code = substitute(code, "import numpy as np\n", "import numpy as np\nfrom tt_history import snapshot\n")
    code = substitute(code, "SI_SIZE = SI_TRACE_ORDER + 1", f"""SI_H_MODE, SI_H_COUNT, SI_H_GATE, SI_H_RETRY, SI_H_DATA = range(SI_TRACE_ORDER + 1, SI_TRACE_ORDER + 6)
H_FIELDS = 5
H_INHERITED = {INHERITED}
SI_SIZE = SI_H_DATA + {LIMIT} * H_FIELDS


@njit(cache=False)
def h_event(sinfo, a, b, c, d, e):
    n = sinfo[SI_H_COUNT]
    offset = SI_H_DATA + n * H_FIELDS
    if offset + H_FIELDS <= sinfo.size:
        sinfo[offset] = a
        sinfo[offset + 1] = b
        sinfo[offset + 2] = c
        sinfo[offset + 3] = d
        sinfo[offset + 4] = e
    sinfo[SI_H_COUNT] = n + 1
""")
    store = "    tt[2 * idx + 1] = tt_pack(move, score, depth, flag, gen)\n"
    code = substitute(code, store, store + """

@njit(cache=False)
def h_store(tt, key, move, score, depth, flag, ply, gen, raw, sinfo):
    if sinfo[SI_H_MODE] == 1:
        idx = 2 * (key & TT_MASK)
        old_key, old_data = tt[idx], tt[idx + 1]
        tt_store(tt, key, move, score, depth, flag, ply, gen, raw)
        if tt[idx] != old_key or tt[idx + 1] != old_data:
            stamp = 32 * sinfo[SI_TRACE_ITER] + sinfo[SI_H_RETRY]
            h_event(sinfo, key, tt[idx], tt[idx + 1], stamp, ply)
    else:
        tt_store(tt, key, move, score, depth, flag, ply, gen, raw)
""")
    start, tail = code.split("def qsearch(", 1)
    qs, neg = tail.split("def negamax(", 1)
    for call in (
        "tt_store(tt, key, 0, stand, 0, TT_LOWER, ply, sinfo[SI_GEN], raw)",
        "tt_store(tt, key, best_move, best, 0, flag, ply, sinfo[SI_GEN], raw)",
    ):
        qs = substitute(qs, call, call.replace("tt_store", "h_store")[:-1] + ", sinfo)")
    call = "tt_store(tt, key, best_move, best, depth, flag, ply, sinfo[SI_GEN], raw)"
    neg = substitute(neg, call, call.replace("tt_store", "h_store")[:-1] + ", sinfo)")
    qs = substitute(qs, "    tt_hit = tt_match(tt, idx, key)\n", """    if sinfo[SI_H_MODE] == 2:
        h_event(sinfo, key, ply, 0, tt[2 * idx], tt[2 * idx + 1])
    tt_hit = tt_match(tt, idx, key)
    gate = 0
""")
    qs = substitute(qs, "        data = tt[2 * idx + 1]\n", """        data = tt[2 * idx + 1]
        if data & H_INHERITED:
            gate = sinfo[SI_H_GATE]
""")
    qs = substitute(qs, "        if not pv_node:\n", "        if not pv_node and (gate & 2) == 0:\n")
    qs = substitute(qs, "        if tt_hit and ((tt_flag", "        if tt_hit and (gate & 8) == 0 and ((tt_flag")
    qs = substitute(qs, "        if m == tt_move:\n", "        if m == tt_move and (gate & 1) == 0:\n")
    neg = substitute(neg, "    traced = on_trace(hs, hl, ply, sinfo)\n", f"""    traced = on_trace(hs, hl, ply, sinfo)
    if sinfo[SI_H_MODE] == 1 and traced and ply == {ply} and excluded == 0:
        with objmode():
            snapshot(depth, alpha, beta, can_null, cut_node, {", ".join(ARRAYS)})
""")
    neg = substitute(neg, "    if excluded == 0 and tt_match(tt, idx, key):\n", """    gate = 0
    if excluded == 0 and sinfo[SI_H_MODE] == 2:
        h_event(sinfo, key, ply, depth, tt[2 * idx], tt[2 * idx + 1])
    if excluded == 0 and tt_match(tt, idx, key):
""")
    neg = substitute(neg, "        data = tt[2 * idx + 1]\n", """        data = tt[2 * idx + 1]
        if data & H_INHERITED:
            gate = sinfo[SI_H_GATE]
""")
    neg = substitute(neg, "        if use_bound:\n", "        if use_bound and (gate & 2) == 0:\n")
    neg = substitute(neg, "        if tt_hit:\n", "        if tt_hit and (gate & 8) == 0:\n")
    neg = substitute(neg, "    tt_ext = 0\n", "    se_ok = se_ok and (gate & 4) == 0\n    tt_ext = 0\n")
    neg = substitute(neg, "    prev_pt = ss[row - 1, SS_PT]", "    if gate & 16:\n        tt_ext = 0\n    prev_pt = ss[row - 1, SS_PT]")
    neg = substitute(neg, "    score_moves(bd, mv, sc, n, tt_move,", "    score_moves(bd, mv, sc, n, 0 if gate & 1 else tt_move,")
    path.write_text(start + "def qsearch(" + qs + "def negamax(" + neg, encoding="utf-8", newline="\n")
    path = scratch / "zengine.py"
    body = path.read_text(encoding="utf-8")
    body = substitute(body, "        if trace_move:\n", "        self.sinfo[zs.SI_H_MODE] = 1\n        if trace_move:\n")
    body = substitute(body, "            while True:\n                self.sinfo[zs.SI_ROOT_BEST]",
                      "            self.sinfo[zs.SI_H_RETRY] = 0\n            while True:\n                self.sinfo[zs.SI_ROOT_BEST]")
    body = substitute(body, "                if self.sinfo[zs.SI_STOP]:\n                    break\n                if score <= alpha:",
                      "                self.sinfo[zs.SI_H_RETRY] += 1\n                if self.sinfo[zs.SI_STOP]:\n                    break\n                if score <= alpha:")
    path.write_text(body, encoding="utf-8", newline="\n")


def capture(engine, study, game):
    import chess
    import numpy as np
    import tt_history as callbacks
    import zboard as zb
    import zsearch as zs

    case_index, ply, actual = INPUTS[game]
    raw = study / "raw"
    case = read(raw / "cases.json")[case_index]
    assert case["game"] == game
    line, watched_plies = CASES[case_index]
    board = chess.Board(case["fen"])
    keys = []
    order = 0
    for i, move in enumerate(line):
        if game == 283 and i == 4:
            zb.set_fen(engine.bd, engine.st, board.fen(en_passant="fen"))
            n = zb.gen_moves(engine.bd, engine.st, engine.mvbuf[0], False)
            order, = (int(m) for m in engine.mvbuf[0, :n] if zb.move_to_uci(m) == move)
        board.push_uci(move)
        zb.set_fen(engine.bd, engine.st, board.fen(en_passant="fen"))
        keys.append(int(zb.compute_hash(engine.bd, engine.st)))
    watched = [keys[i - 1] for i in watched_plies]
    ordinary = choices(raw)["net4"][case_index]["iterations"]
    if game == 283:
        ref = read(study / "reply-raw/knight-probe-16-full-depth-and-order.json")
        ordinary = ref["variants"]["full-depth-and-order"]["iterations"]
    row, = [row for path in raw.glob("forced-net4-*.json") for row in read(path)["results"] if row["case"] == case_index]
    expected = {"ordinary": ordinary, "isolated": row["forced"][line[0]]}
    states = {arm: {} for arm in expected}
    for arm, state in states.items():
        engine.new_game()
        engine.sinfo[:] = 0
        engine.last_move = 0
        callbacks.CAPTURE = actual[arm], state
        settings = {"force_root": line[0]} if arm == "isolated" else ({"trace_lmr": 2, "trace_order": order} if game == 283 else {})
        with redirect_stdout(io.StringIO()):
            engine.search(case["fen"], 60000, 60000, max_depth=18, allow_rescue=False,
                          trace_move=line[0], trace_keys=tuple(keys), **settings)
        assert not engine.last_info["stats"]["stop"] and engine.sinfo[zs.SI_H_COUNT] < LIMIT
        observed = [{k: v for k, v in it.items() if k != "ms"} for it in engine.last_info["iterations"]]
        assert observed == expected[arm] and state, (arm, observed)
        assert not (state["tt"][1::2] & INHERITED).any()
    callbacks.CAPTURE = None
    a, b = states.values()
    live = int(a["st"][zb.ST_HISTLEN]) + ply + 1
    assert all(np.array_equal(a[name], b[name]) for name in ("bd", "st"))
    assert np.array_equal(a["hs"][:live], b["hs"][:live])
    return states, watched, case["fen"], expected


def analyze(engine, states, watched, game, out, metadata):
    import numpy as np
    import zboard as zb
    import zsearch as zs

    ordinary, isolated = (s["tt"].reshape(-1, 2) for s in states.values())
    entries = {"ordinary": ordinary, "isolated": isolated}
    watched_slots = [k & zs.TT_MASK for k in watched]
    _, _, actual = INPUTS[game]
    wide = actual["isolated"][1:3]
    runs = []

    def run(label, base="ordinary", donor=False, slots=(), gate=0, audit=False, params=None, tag_slots=None):
        state = states[base]
        src = entries[base]
        other = entries["isolated" if base == "ordinary" else "ordinary"]
        a = {name: state[name].copy() for name in ARRAYS}
        table = a["tt"].reshape(-1, 2)
        if donor:
            table[:] = other
            if len(slots):
                table[slots] = src[slots]
        elif len(slots):
            table[slots] = other[slots]
        if tag_slots is None:
            table[:, 1] |= np.where(table[:, 1] != 0, INHERITED, 0)
        elif len(tag_slots):
            table[tag_slots, 1] |= np.where(table[tag_slots, 1] != 0, INHERITED, 0)
        sinfo = np.zeros(zs.SI_H_DATA + (250_000 * zs.H_FIELDS if audit else 0), dtype=np.int64)
        sinfo[:zs.SI_H_DATA] = a["sinfo"]
        for key in (zs.SI_NODES, zs.SI_STOP, zs.SI_CHECK, zs.SI_TRACE_ITER, zs.SI_H_COUNT, zs.SI_TRACE_ID):
            sinfo[key] = 0
        sinfo[zs.SI_H_MODE] = 2 if audit else 0
        sinfo[zs.SI_H_GATE] = gate
        sinfo[zs.SI_TRACE_LMR], sinfo[zs.SI_TRACE_TT], sinfo[zs.SI_TRACE_ORDER] = -1, -1, 0
        a["tinfo"][0] = time.perf_counter() + 30
        depth, alpha, beta, can_null, cut = params or (18, *wide, True, False)
        score = zs.negamax(a["bd"], a["st"], a["undo"], a["hs"], a["mvbuf"], a["scbuf"], depth, alpha, beta,
                           sinfo, a["tinfo"], a["tt"], a["killers"], a["history"], a["cont"], a["caphist"],
                           a["counter"], a["ss"], a["sbuf"], a["corr"], engine.mode, engine.tbl_mg, engine.tbl_eg,
                           a["acc"], engine.w1, engine.w2, engine.b2, can_null, cut)
        assert not sinfo[zs.SI_STOP] and np.array_equal(a["st"], state["st"])
        count = int(sinfo[zs.SI_H_COUNT])
        assert count < 250_000
        runs.append(dict(label=label, base=base, donor=donor, slots=len(slots), gates=gate, score=int(score),
                         nodes=int(sinfo[zs.SI_NODES]), depth=depth, window=[alpha, beta], cut=cut, can_null=can_null))
        return runs[-1], sinfo[zs.SI_H_DATA:zs.SI_H_DATA + count * zs.H_FIELDS].reshape(-1, zs.H_FIELDS)

    original = [run("original", base=base, params=params)[0]["score"] for base, params in actual.items()]
    assert original == ([175, 0] if game == 283 else [-33, -30]), original
    base, _ = run("ordinary", audit=True)
    iso, _ = run("isolated", base="isolated")
    full, probes = run("full-donor", donor=True, audit=True)
    assert [base["score"], iso["score"], full["score"]] == ([61, 0, 0] if game == 283 else [-57, -30, -32])
    run("reverse-full", base="isolated", donor=True)
    run("watched-only", slots=watched_slots)
    run("all-except-watched", donor=True, slots=watched_slots)
    for name, gate in GATES.items():
        run("watched-only-" + name, slots=watched_slots, gate=gate, tag_slots=watched_slots)
        run("all-except-watched-" + name, donor=True, slots=watched_slots, gate=gate)
    for scope, settings in (("donor", {"donor": True}), ("native", {"base": "isolated"})):
        for count in (1, 2, 3):
            for combo in itertools.combinations((1, 2, 4), count):
                run(scope + "-ablation", gate=sum(combo), **settings)
        for gate in (8, 16):
            run(scope + "-ablation", gate=gate, **settings)
    # Replay the differing buckets touched by the full donor traversal.
    visited = np.unique(probes[:, 0] & zs.TT_MASK)
    changed = visited[(ordinary[visited] != isolated[visited]).any(axis=1)]
    replay, _ = run("visited-only", slots=changed)
    assert (replay["score"], replay["nodes"]) == (full["score"], full["nodes"]), replay

    def provenance(state, table):
        selected = set(map(int, changed)) | set(watched_slots)
        latest = {}
        first = {}
        for key, head, data, stamp, ply in state["writes"].tolist():
            index = key & zs.TT_MASK
            if index not in selected:
                continue
            stamp = [stamp // 32, stamp % 32, ply]
            if table[index, 0] == head and table[index, 1] == data:
                first.setdefault(index, stamp)
            latest[index] = stamp
        return first, latest

    first, last = {label: {} for label in entries}, {label: {} for label in entries}
    for label, state in states.items():
        first[label], last[label] = provenance(state, entries[label])
    # Compare broad age cohorts, then minimize the sufficient subset at the
    # prespecified criterion of an in-window score. Store each tested bucket set.
    cohorts = {}
    for label, low, high in (("through-12", 0, 12), ("through-16", 0, 16), ("recent", 17, 18),
                             ("recent-or-deletions", -1, -1), ("deletions", 0, 0)):
        indices = []
        for slot in map(int, changed):
            age = last["isolated"].get(slot, [0])[0]
            if low <= age <= high or (label == "recent-or-deletions" and (age == 0 or age >= 17)):
                indices.append(slot)
        cohorts[label] = indices
        run("only-" + label, slots=indices)
    first_ply = {}
    for key, ply, *_ in probes:
        first_ply.setdefault(int(key & zs.TT_MASK), int(ply))
    for label, indices in (
        ("within-four-plies", [int(i) for i in changed if first_ply[int(i)] <= INPUTS[game][1] + 4]),
        ("has-hash-move", [int(i) for i in changed if isolated[i, 1] & 0x1FFFFF]),
        ("donor-stored-depth>=8", [int(i) for i in changed if isolated[i, 1] >> 37 & 255 >= 8]),
    ):
        cohorts[label] = indices
        run("only-" + label, slots=indices)
    subsets = []
    keep = list(map(int, changed))
    width = 2
    attempts = 0
    while len(keep) > 1 and attempts < 48:
        for group in np.array_split(keep, min(width, len(keep))):
            remove = set(map(int, group))
            trial = [i for i in keep if i not in remove]
            result, _ = run("minimize", slots=trial)
            accepted = wide[0] < result["score"] < wide[1]
            subsets.append(dict(removed=sorted(remove), accepted=accepted, score=result["score"]))
            attempts += 1
            if accepted:
                keep = trial
                width = max(2, width - 1)
                break
            if attempts >= 48:
                break
        else:
            if width >= len(keep):
                break
            width = min(width * 2, len(keep))
    run("retained-subset", slots=keep)
    for name, gate in GATES.items():
        run("retained-subset-" + name, slots=keep, gate=gate)
        run("retained-donor-only-" + name, slots=keep, gate=gate, tag_slots=keep)
    used = {}
    changed_set = set(map(int, changed))
    for key, ply, depth, head, data in probes.tolist():
        slot = key & zs.TT_MASK
        if slot in changed_set and data & INHERITED and (head ^ key) & ~0xFFFF == 0:
            stats = used.setdefault(slot, [0, ply, depth])
            stats[0] += 1
    summary = []
    for slot in sorted(changed_set | set(watched_slots)):
        row = {"slot": slot, "probe": used.get(slot), "watched": slot in watched_slots}
        for label, table in entries.items():
            key, data = map(int, table[slot])
            row[label] = dict(key_high=key & ~0xffff, raw=((key & 0xffff) ^ 0x8000) - 0x8000,
                              score=((data >> 21) & 0xffff) - 32768, depth=(data >> 37) & 255, flag=(data >> 45) & 3,
                              move=zb.move_to_uci(data & 0x1fffff) if data & 0x1fffff else None,
                              first=first[label].get(slot), latest=last[label].get(slot))
        summary.append(row)
    write(out, dict(game=game, **metadata, gates=GATES, runs=runs, subsets=subsets, cohorts=cohorts,
                    selected=keep, watched=watched_slots, visited=len(visited), slots=summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=int, choices=INPUTS)
    parser.add_argument("source", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("study", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    source, scratch, study, out = (p.resolve() for p in (args.source, args.scratch, args.study, args.out))
    prepare(source, scratch, study, INPUTS[args.game][1])
    engine = engine_for(scratch, 0 if args.game == 86 else 2)
    states, watched, fen, iterations = capture(engine, study, args.game)
    metadata = dict(fen=fen, iterations=iterations,
                    source={name: digest(scratch / name) for name in ("zsearch.py", "zengine.py", "weights.npz")})
    analyze(engine, states, watched, args.game, out, metadata)
