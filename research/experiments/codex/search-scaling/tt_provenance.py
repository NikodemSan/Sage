"""Trace writes, reads and search decisions for two TT slots in a scratch build."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path

from force_root import substitute
from matched_state import engine_for
from probe import CPUS, choices, digest, read, write
from trace_reply import prepare as prepare_trace


CASES = {
    16: (("e1e5", "c6e5", "c4f4", "h6f7", "g5e7", "f8g8", "g6f7", "e5f7"), (5, 8)),
    20: (("g4f5", "g5f5", "h7f5", "e6f5", "c3c4"), (4, 5)),
    17: (("e4g3", "h4g3", "e1e8", "f8e8", "h1g1"), (1, 5)),
    18: (("a8e8", "f3f2"), (1, 2)),
    13: (("a6a7", "e8e7", "b6b5"), (2, 3)),
}
EVENTS = {
    "pass_start": "iteration retry alpha beta",
    "pass_end": "iteration retry score stopped",
    "slots": "iteration retry stage first_key first_data second_key second_data",
    "enter": "visit iteration retry key ply depth alpha beta pv cut can_null excluded half prefix",
    "probe": "visit kind key ply depth alpha beta excluded old_key old_data",
    "hit": "visit kind flag depth score move cutoff",
    "static": "visit raw corrected static",
    "singular": "visit eligible depth tt_depth tt_move tt_flag tt_score",
    "aux": "visit kind depth alpha beta score",
    "extension": "visit extension",
    "edge": "visit ply move order stage depth alpha beta cut score",
    "exit": "visit reason score",
    "capture": "visit first_key first_data second_key second_data",
    "store": "visit kind key ply half depth alpha beta score move flag generation raw old_key old_data new_key new_data",
}


def prepare(source, scratch, study):
    prepare_trace(source, scratch, study / "raw", intervention=True)
    path = scratch / "zsearch.py"
    code = path.read_text(encoding="utf-8")
    code = substitute(code, "SI_SIZE = SI_TRACE_ORDER + 1", """SI_PROV_FIRST, SI_PROV_SECOND, SI_PROV_RETRY, SI_PROV_VISIT = range(SI_TRACE_ORDER + 1, SI_TRACE_ORDER + 5)
SI_SIZE = SI_PROV_VISIT + 1


@njit(cache=False, inline='always')
def watched_slot(sinfo, idx):
    return sinfo[SI_TRACE_MOVE] != 0 and (idx == sinfo[SI_PROV_FIRST] or idx == sinfo[SI_PROV_SECOND])


@njit(cache=False, inline='always')
def provenance_prefix(hs, hl, ply, sinfo):
    if sinfo[SI_TRACE_MOVE] == 0 or ply > sinfo[SI_TRACE_LEN]:
        return False
    for i in range(ply):
        if hs[hl + i + 1] != sinfo[SI_TRACE_KEYS + i]:
            return False
    return True
""")
    mark = "    tt[2 * idx + 1] = tt_pack(move, score, depth, flag, gen)\n"
    code = substitute(code, mark, mark + """

@njit(cache=False)
def provenance_store(tt, key, move, score, depth, flag, ply, gen, raw,
                     sinfo, visit, kind, alpha, beta, half):
    idx = key & TT_MASK
    if watched_slot(sinfo, idx):
        old_key, old_data = tt[2 * idx], tt[2 * idx + 1]
        tt_store(tt, key, move, score, depth, flag, ply, gen, raw)
        print("store", visit, kind, key, ply, half, depth, alpha, beta, score, move, flag, gen,
              raw, old_key, old_data, tt[2 * idx], tt[2 * idx + 1])
    else:
        tt_store(tt, key, move, score, depth, flag, ply, gen, raw)
""")
    start, tail = code.split("def qsearch(", 1)
    qs, main = tail.split("def negamax(", 1)
    qs = substitute(qs, "    tt_hit = tt_match(tt, idx, key)\n", """    visit = 0
    if watched_slot(sinfo, idx):
        sinfo[SI_PROV_VISIT] += 1
        visit = sinfo[SI_PROV_VISIT]
        print("enter", visit, sinfo[SI_TRACE_ITER], sinfo[SI_PROV_RETRY], key, ply, 0,
              alpha, beta, int(pv_node), -1, -1, 0, st[ST_HALF], 0)
        print("probe", visit, 0, key, ply, 0, alpha, beta, 0, tt[2 * idx], tt[2 * idx + 1])
    alpha_entry = alpha
    tt_hit = tt_match(tt, idx, key)
""")
    qs = substitute(qs, "        if not pv_node:\n            if tt_flag == TT_EXACT or (tt_flag == TT_LOWER and tt_score >= beta) or (tt_flag == TT_UPPER and tt_score <= alpha):\n                return tt_score",
                    """        qs_cut = not pv_node and (tt_flag == TT_EXACT or (tt_flag == TT_LOWER and tt_score >= beta) or (tt_flag == TT_UPPER and tt_score <= alpha))
        if visit:
            print("hit", visit, 0, tt_flag, int((data >> 37) & 0xFF), tt_score, tt_move, int(qs_cut))
        if qs_cut:
            return tt_score""")
    qs = substitute(qs, "tt_store(tt, key, 0, stand, 0, TT_LOWER, ply, sinfo[SI_GEN], raw)",
                    "provenance_store(tt, key, 0, stand, 0, TT_LOWER, ply, sinfo[SI_GEN], raw, sinfo, visit, 1, alpha_entry, beta, st[ST_HALF])")
    qs = substitute(qs, "tt_store(tt, key, best_move, best, 0, flag, ply, sinfo[SI_GEN], raw)",
                    "provenance_store(tt, key, best_move, best, 0, flag, ply, sinfo[SI_GEN], raw, sinfo, visit, 2, alpha_entry, beta, st[ST_HALF])")
    main = substitute(main, "    side = st[ST_SIDE]\n", """    prov_key = hs[hl + ply]
    prov_idx = prov_key & TT_MASK
    prefix = provenance_prefix(hs, hl, ply, sinfo)
    visit = 0
    if prefix or watched_slot(sinfo, prov_idx):
        sinfo[SI_PROV_VISIT] += 1
        visit = sinfo[SI_PROV_VISIT]
        print("enter", visit, sinfo[SI_TRACE_ITER], sinfo[SI_PROV_RETRY], prov_key, ply, depth,
              alpha, beta, int(pv_node), int(cut_node), int(can_null), excluded, st[ST_HALF], int(prefix))
        if prefix and ply == 5 and sinfo[SI_TRACE_ITER] == 18 and excluded == 0:
            first, second = 2 * sinfo[SI_PROV_FIRST], 2 * sinfo[SI_PROV_SECOND]
            print("capture", visit, tt[first], tt[first + 1], tt[second], tt[second + 1])
    side = st[ST_SIDE]
""")
    main = substitute(main, "    if excluded == 0 and tt_match(tt, idx, key):\n",
                      """    if visit:
        print("probe", visit, 1, key, ply, depth, alpha, beta, excluded, tt[2 * idx], tt[2 * idx + 1])
    if excluded == 0 and tt_match(tt, idx, key):
""")
    main = substitute(main, '        if traced:\n            print("T",',
                      '        if visit:\n            print("hit", visit, 1, tt_flag, tt_depth, tt_score, tt_move, int(use_bound and not (traced and ply == sinfo[SI_TRACE_TT])))\n        if traced:\n            print("T",')
    main = substitute(main, "    improving = False\n", """    if visit:
        print("static", visit, raw, ss[row, SS_EVAL], static_eval)
    improving = False
""")
    main = substitute(main, "    tt_ext = 0\n", """    if visit:
        print("singular", visit, int(se_ok), depth, tt_depth, tt_move, tt_flag, tt_score)
    tt_ext = 0
""")
    main = substitute(main, '        if traced:\n            print("U",',
                      '        if visit:\n            print("aux", visit, aux, a_depth, a_alpha, a_beta, v)\n        if traced:\n            print("U",')
    main = substitute(main, "    prev_pt = ss[row - 1, SS_PT]", '    if visit:\n        print("extension", visit, tt_ext)\n    prev_pt = ss[row - 1, SS_PT]')
    main = substitute(main, "            if sinfo[SI_STOP] or score <= alpha:\n", """            if visit and (watched_slot(sinfo, prov_idx) or
                          (prefix and ply < sinfo[SI_TRACE_LEN] and hs[hl + ply + 1] == sinfo[SI_TRACE_KEYS + ply])):
                print("edge", visit, ply, m, legal, stage, c_depth, c_alpha, c_beta, int(c_cut), score)
            if sinfo[SI_STOP] or score <= alpha:
""")
    main = substitute(main, "tt_store(tt, key, best_move, best, depth, flag, ply, sinfo[SI_GEN], raw)",
                      "provenance_store(tt, key, best_move, best, depth, flag, ply, sinfo[SI_GEN], raw, sinfo, visit, 3, alpha_orig, beta, st[ST_HALF])")
    main = substitute(main, "            return 0\n        if ply >= 120:",
                      '            if visit:\n                print("exit", visit, 1, 0)\n            return 0\n        if ply >= 120:')
    main = substitute(main, "            return static_eval\n", '            if visit:\n                print("exit", visit, 2, static_eval)\n            return static_eval\n')
    path.write_text(start + "def qsearch(" + qs + "def negamax(" + main, encoding="utf-8", newline="\n")
    path = scratch / "zengine.py"
    code = path.read_text(encoding="utf-8")
    code = substitute(code, "trace_order=0) ->", "trace_order=0, provenance_slots=()) ->")
    code = substitute(code, "        if trace_move:\n", """        if provenance_slots:
            self.sinfo[zs.SI_PROV_FIRST], self.sinfo[zs.SI_PROV_SECOND] = provenance_slots
        if trace_move:
""")
    code = substitute(code, "            while True:\n                self.sinfo[zs.SI_ROOT_BEST]", """            self.sinfo[zs.SI_PROV_RETRY] = 0
            while True:
                retry = int(self.sinfo[zs.SI_PROV_RETRY])
                first, second = (2 * int(self.sinfo[x]) for x in (zs.SI_PROV_FIRST, zs.SI_PROV_SECOND))
                if provenance_slots:
                    print("pass_start", depth, retry, alpha, beta)
                    print("slots", depth, retry, 0, self.tt[first], self.tt[first + 1], self.tt[second], self.tt[second + 1])
                self.sinfo[zs.SI_ROOT_BEST]""")
    code = substitute(code, "                if self.sinfo[zs.SI_STOP]:\n                    break\n                if score <= alpha:",
                      """                if provenance_slots:
                    print("slots", depth, retry, 1, self.tt[first], self.tt[first + 1], self.tt[second], self.tt[second + 1])
                    print("pass_end", depth, retry, score, int(self.sinfo[zs.SI_STOP]))
                self.sinfo[zs.SI_PROV_RETRY] += 1
                if self.sinfo[zs.SI_STOP]:
                    break
                if score <= alpha:""")
    path.write_text(code, encoding="utf-8", newline="\n")


def worker(scratch, study, out, cpu, index, arms):
    engine = engine_for(scratch, cpu)
    import chess
    import zboard as zb
    import zsearch as zs

    raw = study / "raw"
    case = read(raw / "cases.json")[index]
    line, plies = CASES[index]
    board = chess.Board(case["fen"])
    keys = []
    for move in line:
        board.push_uci(move)
        zb.set_fen(engine.bd, engine.st, board.fen(en_passant="fen"))
        keys.append(int(zb.compute_hash(engine.bd, engine.st)))
    watched = [keys[ply - 1] for ply in plies]
    slots = [key & zs.TT_MASK for key in watched]
    assert len(set(slots)) == 2
    if index == 16:
        assert watched == [5844350628522834816, 6593886198062867065]
    ordinary = choices(raw)["net4"][index]["iterations"]
    forced, = [row for file in raw.glob("forced-net4-*.json") for row in read(file)["results"] if row["case"] == index]
    expected = {"ordinary": ordinary, "isolated": forced["forced"][line[0]]}
    if index == 16:
        probe = read(study / "reply-raw/knight-probe-16-full-depth-and-order.json")
        expected["ordinary-derived"] = probe["variants"]["full-depth-and-order"]["iterations"]
    for arm in arms:
        engine.new_game()
        engine.sinfo[:] = 0
        engine.last_move = 0
        settings = {}
        if arm == "isolated":
            settings["force_root"] = line[0]
        if arm == "ordinary-derived":
            # Existing D18 treatment only. Find the move encoding at Be7+'s parent.
            assert index == 16
            before = chess.Board(case["fen"])
            for move in line[:4]:
                before.push_uci(move)
            zb.set_fen(engine.bd, engine.st, before.fen(en_passant="fen"))
            count = zb.gen_moves(engine.bd, engine.st, engine.mvbuf[0], False)
            order, = (m for m in engine.mvbuf[0, :count] if zb.move_to_uci(m) == line[4])
            settings.update(trace_lmr=2, trace_order=order)
        label = out / f"game-{case['game']}-{arm}"
        with label.with_suffix(".log").open("w", encoding="utf-8", newline="\n") as stream, redirect_stdout(stream):
            engine.search(case["fen"], 60000, 60000, max_depth=18, allow_rescue=False,
                          trace_move=line[0], trace_keys=tuple(keys), provenance_slots=slots, **settings)
        iterations = [{k: v for k, v in row.items() if k != "ms"} for row in engine.last_info["iterations"]]
        assert not engine.last_info["stats"]["stop"] and iterations == expected[arm], (arm, iterations)
        records = []
        for line_text in label.with_suffix(".log").read_text(encoding="utf-8").splitlines():
            kind, *values = line_text.split()
            if kind in EVENTS:
                records.append({"event": kind, **dict(zip(EVENTS[kind].split(), map(int, values), strict=True))})
        slots_events = [r for r in records if r["event"] == "slots"]
        assert slots_events[0]["first_key"] == slots_events[0]["second_key"] == 0
        # Every attempted write is recorded. Reconstruct the two buckets from an empty table.
        state = {slot: (0, 0) for slot in slots}
        for r in records:
            if r["event"] == "store":
                slot = r["key"] & zs.TT_MASK
                assert state[slot] == (r["old_key"], r["old_data"]), r
                state[slot] = (r["new_key"], r["new_data"])
            elif r["event"] in ("slots", "capture"):
                assert state[slots[0]] == (r["first_key"], r["first_data"]), r
                assert state[slots[1]] == (r["second_key"], r["second_data"]), r
        if index == 16 and arm != "ordinary":
            ref = read(study / "matched-raw/matched.json")["capture"]["captures"]
            ref = ref["isolated" if arm == "isolated" else "ordinary"]
            capture, = [r for r in records if r["event"] == "capture" and
                        r["first_key"] & ~0xFFFF == watched[0] & ~0xFFFF
                        and r["second_key"] & ~0xFFFF == watched[1] & ~0xFFFF]
            visit, = [r for r in records if r["event"] == "enter" and r["visit"] == capture["visit"]]
            assert all(visit[field] == ref[field] for field in ("depth", "alpha", "beta", "cut", "can_null"))
            assert (capture["first_data"] >> 37 & 255, capture["second_data"] >> 37 & 255) == (
                (18, 19) if arm == "isolated" else (12, 7))
        moves = {str(m): zb.move_to_uci(m) for r in records for k in ("move", "tt_move", "excluded")
                 if (m := r.get(k))}
        for r in records:
            if r["event"] in ("store", "probe"):
                for field in ("old_data", "new_data"):
                    if (m := r.get(field, 0) & 0x1FFFFF):
                        moves[str(m)] = zb.move_to_uci(m)
        write(label.with_suffix(".json"), dict(case=index, game=case["game"], fen=case["fen"], arm=arm,
                                              path=list(line), keys=keys, targets=watched, slots=slots,
                                              moves=moves, iterations=iterations, events=records, cpu=cpu,
                                              source={name: digest(scratch / name) for name in ("zsearch.py", "zengine.py", "weights.npz")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Pinned forced-root Net 4 scratch source")
    parser.add_argument("scratch", type=Path, help="New directory for instrumented engine")
    parser.add_argument("study", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cases", nargs="+", type=int, choices=CASES, default=[16])
    parser.add_argument("--reuse", action="store_true", help="Reuse the prepared scratch engine")
    args = parser.parse_args()
    source, scratch, study, out = (p.resolve() for p in (args.source, args.scratch, args.study, args.out))
    out.mkdir(exist_ok=False)
    if not args.reuse:
        prepare(source, scratch, study)
    with ProcessPoolExecutor(max_workers=len(args.cases)) as pool:
        jobs = [pool.submit(worker, scratch, study, out, cpu, index,
                            ("ordinary", "isolated", "ordinary-derived") if index == 16 else ("ordinary", "isolated"))
                for index, cpu in zip(args.cases, CPUS)]
        for job in jobs:
            job.result()
