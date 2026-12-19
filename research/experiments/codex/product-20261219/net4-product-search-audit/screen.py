"""Fixed-work Product decision screen and independent forced-move grading on Windows."""
import contextlib
import ctypes
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from build import (BASE, CASES, CPUS, DIAGNOSTICS, JUDGE, NODES, R, SF, VERIFY_IDS,
                   lock, read, save, sha)

RAW = R / "raw"
LOCK = R / "lock.json"
N = 720
ORDER = {"BC": ("control", "trial"), "CB": ("trial", "control")}


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def check_lock():
    assert __debug__, "run without optimization"
    assert read(LOCK) == lock(), "frozen input drift"


def verify_record(path):
    obj = read(path)
    assert obj["lock"] == sha(LOCK), path
    return obj


def persist(path, obj):
    assert "lock" not in obj
    save(path, dict(obj, lock=sha(LOCK)))


def line_file(path, rows):
    if path.exists():
        assert [json.loads(s) for s in path.read_text(encoding="utf8").splitlines()] == rows, path
        return
    with path.open("x", encoding="utf8", newline="\n") as f:
        for row in rows:
            print(json.dumps(row, allow_nan=False, separators=(",", ":")), file=f)


def cases():
    assert sha(CASES) == read(LOCK)["inputs"]["net4-width512-phase/Stage1/sample.json"]
    rows = read(CASES)["cases"]
    assert len(rows) == N and len({r["game"] for r in rows}) == N
    assert all(r["id"] == i and len(r["picks"]) == 1 for i, r in enumerate(rows))
    return rows


def board(case):
    import chess
    b = chess.Board()
    for u in case["history"]:
        b.push_uci(u)
    p = case["picks"][0]
    assert p["order"] in ORDER and b.ply() == p["ply"]
    assert b.is_valid() and b.fen() == p["fen"]
    assert b.legal_moves.count() >= 2 and not b.is_game_over()
    assert not b.is_repetition(3) and not b.is_fifty_moves()
    return b


def descriptor(case, b):
    p = case["picks"][0]
    return dict(id=case["id"], game=case["game"], eco=case["eco"], fen=b.fen(),
                history=case["history"], order=p["order"], ply=p["ply"],
                pieces=len(b.piece_map()), side=b.fen().split()[1])


def config(cpu):
    assert cpu in CPUS
    mask = ctypes.c_size_t(1 << cpu)
    k = ctypes.WinDLL("kernel32")
    assert k.SetProcessAffinityMask(ctypes.c_void_p(-1), mask)
    for name in tuple(os.environ):
        if name.startswith("SAGE_"):
            del os.environ[name]
    os.environ.update(SAGE_NUMBA_CACHE="0", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                      MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")


def load_engine(dest):
    sys.path.insert(0, str(dest))
    start = time.monotonic()
    import chess, numpy as np, numba, zboard as zb, zengine as ze, zeval, zsearch as zs
    for mod in (zb, ze, zeval, zs):
        assert Path(mod.__file__).resolve().parent == dest
    e = ze.Engine(str(dest / "weights.npz"))
    assert e.tt.nbytes == 128 * 1024**2 and e.w1.shape == (6145, 1024) and e.mode == 1
    assert zs.TT_SIZE == 8388608
    versions = dict(python=sys.version, numba=numba.__version__, numpy=np.__version__,
                    chess=chess.__version__, params=zs.PARAMS, import_seconds=time.monotonic() - start)
    if dest != BASE:
        # Check the compiled helper independently of the pure-Python sanity suite.
        from signal_update import update_signal
        import random
        rng = random.Random(19122648)
        for _ in range(257):
            v = [rng.randint(-1600, 1600), rng.randint(0, 64), rng.randint(-1280, 1280),
                 rng.randint(-600, 600), rng.randint(-600, 600)]
            assert tuple(zs.update_signal(*[np.int32(x) for x in v])) == update_signal(*v)
    return e, versions


def memory(e):
    # The extra stack column is ephemeral instrumentation. Original four columns must match.
    h = hashlib.sha256()
    for a in (e.sinfo[:12], e.tt, e.corr, e.history[:2], e.cont, e.killers, e.caphist,
              e.ss[:, :4].copy(), e.counter, e.bd, e.st, e.hs, e.undo, e.acc, e.mvbuf, e.scbuf, e.sbuf):
        h.update(memoryview(a))
    return h.hexdigest()


def replay(e, b, kind, cap):
    import numpy as np, zboard as zb, zsearch as zs
    probe = zs.SI_SIZE == 13 + len(DIAGNOSTICS)
    height = {"control": 2, "trial": 4, "passive": 5}[kind]
    if probe:
        e.history = np.zeros((height, 14400), np.int32)
        e.node_cap = cap
    else:
        assert height == len(e.history) and not cap and kind != "passive"
    e.new_game()
    # Ensure callers do not inherit even unsearched state from an earlier root.
    for name in ("sinfo", "tinfo", "mvbuf", "scbuf", "ss", "killers", "acc", "sbuf"):
        getattr(e, name).fill(0)
    e.bd, e.st, e.undo, e.hs = zb.new_state()
    e.last_move = 0
    e.last_info = {}
    e.last_fen = ""
    e.abort = False
    import chess
    cursor = chess.Board()
    for move in b.move_stack:
        zb.set_fen(e.bd, e.st, cursor.fen())
        e.game_hashes.append(int(zb.compute_hash(e.bd, e.st)))
        cursor.push(move)
    assert cursor.fen() == b.fen()
    history = e.game_hashes.copy()
    fen = b.fen()
    t = time.perf_counter_ns()
    move, score, depth = e.search(fen, 1000000, 1000000, max_depth=64 if cap else 15, allow_rescue=False)
    elapsed = time.perf_counter_ns() - t
    assert e.game_hashes[:-1] == history and len(e.game_hashes) == b.ply() + 1
    assert e.st[zb.ST_PLY] == 0 and zb.compute_hash(e.bd, e.st) == e.game_hashes[-1]
    info = e.last_info
    assert b.parse_uci(move) and zb.move_to_uci(e.last_move) == move
    assert not info["fallback"] and not info["forced_move"] and not info["anti_repeat"]["triggered"]
    assert score == info["score_cp"] and depth == info["depth"] and depth > 0
    stats = {k: int(v) for k, v in info["stats"].items()}
    assert 0 < stats["nodes"] and len(info["iterations"]) == depth
    assert elapsed < 900_000_000_000
    if cap:
        assert (stats["nodes"] == cap and stats["stop"]) or (
            stats["nodes"] < cap and not stats["stop"] and abs(score) > zs.MATE_BOUND)
    else:
        assert not stats["stop"] and (depth == 15 or abs(score) > zs.MATE_BOUND)
    out = dict(move=move, score_cp=int(score), depth=int(depth), ns=elapsed,
               nodes=stats["nodes"], stats=stats, partial=bool(info["partial_iteration_used"]),
               iterations=info["iterations"])
    if probe:
        count = dict(zip(DIAGNOSTICS, map(int, e.sinfo[13:]), strict=True))
        assert count["samples"] >= count["changed_entry"] >= 0
        assert count["menus"] >= count["menu_first_changes"] >= 0
        assert count["ordinary_reductions"] >= count["more_depth"] + count["less_depth"]
        assert count["history_tests"] >= count["more_pruning"] + count["less_pruning"]
        assert count["quiet_scores"] >= count["nonzero_prior"]
        if kind == "control":
            assert not any(count.values())
        out["diagnostics"] = count
    if not cap:
        out["state"] = memory(e)
        if height >= 4:
            assert np.max(np.abs(e.history[2:4, 2:])) <= 1280
            assert np.max(np.abs(e.history[2:4, 0])) <= 1600
            assert np.max(e.history[2:4, 1]) <= 64
            out["prior_digest"] = hashlib.sha256(memoryview(e.history[2:4])).hexdigest()
    return out


def same(a, b):
    for key in ("move", "score_cp", "depth", "nodes", "stats", "partial", "state"):
        assert a[key] == b[key], (key, a[key], b[key])
    for x, y in zip(a["iterations"], b["iterations"], strict=True):
        assert {k: v for k, v in x.items() if k != "ms"} == {k: v for k, v in y.items() if k != "ms"}
    if "prior_digest" in b:
        assert a["prior_digest"] == b["prior_digest"]


def release(kind, cpu):
    dest = BASE if kind == "control" else R / "trial"
    cases_by_id = cases()
    e, env = load_engine(dest)
    rows = []
    for i in VERIFY_IDS:
        b = board(cases_by_id[i])
        rows.append(dict(id=i, fen=b.fen(), record=replay(e, b, kind, 0)))
    persist(RAW / (kind + ".json"), dict(kind=kind, cpu=cpu, env=env, rows=rows))


def check_passive(row, source):
    for name, expected in source.items():
        entry = expected["rows"][VERIFY_IDS.index(row["id"])]
        assert entry["id"] == row["id"] and entry["fen"] == row["fen"]
        same(row[name], entry["record"])
    same(row["passive"], row["control"])


def worker(cpu):
    index = CPUS.index(cpu)
    panel = cases()
    src = {arm: verify_record(RAW / (arm + ".json")) for arm in ("control", "trial")}
    e, env = load_engine(R / "probe")
    audit = RAW / f"verify-{cpu}.json"
    if not audit.exists():
        checks = []
        for i in VERIFY_IDS[index::len(CPUS)]:
            b = board(panel[i])
            row = dict(id=i, fen=b.fen())
            for kind in ("control", "passive", "trial"):
                row[kind] = replay(e, b, kind, 0)
            check_passive(row, src)
            checks.append(row)
        persist(audit, dict(cpu=cpu, env=env, rows=checks))
    for row in verify_record(audit)["rows"]:
        check_passive(row, src)
    for case in panel[index::len(CPUS)]:
        i = case["id"]
        path = RAW / "search" / f"{i:03}.json"
        if path.exists():
            assert verify_record(path)["id"] == i
            continue
        b = board(case)
        row = descriptor(case, b)
        for kind in ORDER[row["order"]]:
            row[kind] = replay(e, b, kind, NODES)
        row["cpu"] = cpu
        persist(path, row)
    print("Orders and choices complete", cpu, flush=True)


def verify_choice(row, b):
    assert b.parse_uci(row["move"]) and row["depth"] == len(row["iterations"]) > 0
    assert row["nodes"] == row["stats"]["nodes"] and row["ns"] > 0
    assert 0 < row["nodes"] <= NODES
    if row["stats"]["stop"]:
        assert row["nodes"] == NODES
    else:
        assert abs(row["score_cp"]) > 29000
    last = 0
    for depth, r in enumerate(row["iterations"], 1):
        assert r["depth"] == depth and b.parse_uci(r["move"])
        assert last < r["nodes"] <= row["nodes"]
        last = r["nodes"]
    if not row["partial"]:
        assert row["iterations"][-1]["move"] == row["move"]
        assert row["iterations"][-1]["score_cp"] == row["score_cp"]
    else:
        assert row["stats"]["stop"]
    assert len(row["diagnostics"]) == len(DIAGNOSTICS)


def checked_decisions():
    panel = cases()
    src = {arm: verify_record(RAW / (arm + ".json")) for arm in ("control", "trial")}
    audits = []
    for cpu in CPUS:
        meta = verify_record(RAW / f"verify-{cpu}.json")
        assert meta["cpu"] == cpu
        for row in meta["rows"]:
            check_passive(row, src)
            audits.append(row)
    assert sorted(row["id"] for row in audits) == list(VERIFY_IDS)
    counts = {name: sum(row["passive"]["diagnostics"][name] for row in audits) for name in DIAGNOSTICS}
    assert counts["samples"] > 0 and counts["nonzero_prior"] > 0
    decisions = []
    for i, case in enumerate(panel):
        row = verify_record(RAW / "search" / f"{i:03}.json")
        b = board(case)
        assert row["cpu"] == CPUS[i % len(CPUS)]
        for name, value in descriptor(case, b).items():
            assert row[name] == value
        for kind in ("control", "trial"):
            verify_choice(row[kind], b)
        assert not any(row["control"]["diagnostics"].values())
        decisions.append(row)
    assert sum(d["trial"]["diagnostics"]["changed_entry"] for d in decisions) > 0
    return decisions, counts


def grade(eng, b, u):
    import chess.engine
    # Exactly the same Stockfish conditions as the earlier Stage1 teacher.
    trace = []
    max_nodes = 0
    with eng.analysis(b, chess.engine.Limit(nodes=JUDGE), game=object(), root_moves=[b.parse_uci(u)]) as feed:
        for row in feed:
            max_nodes = max(max_nodes, int(row.get("nodes", 0)))
            if not row.get("pv") or "score" not in row or "wdl" not in row:
                continue
            if row.get("upperbound") or row.get("lowerbound"):
                continue
            pv = [m.uci() for m in row["pv"][:10]]
            assert pv[0] == u
            score = row["score"].pov(b.turn)
            trace.append(dict(cp=score.score(mate_score=10000), mate=score.mate(),
                              wdl=list(row["wdl"].pov(b.turn)), pv=pv,
                              depth=row["depth"], nodes=row["nodes"]))
    assert trace and (max_nodes >= JUDGE or trace[-1]["mate"] is not None), (b.fen(), u, max_nodes)
    return dict(max_nodes=max_nodes, trace=trace)


def check_trace(b, u, v):
    assert v["trace"] and (v["max_nodes"] >= JUDGE or v["trace"][-1]["mate"] is not None)
    last = 0
    for row in v["trace"]:
        assert row["pv"][0] == u and sum(row["wdl"]) == 1000 and min(row["wdl"]) >= 0
        assert last <= row["nodes"] <= v["max_nodes"] and row["depth"] > 0
        last = row["nodes"]
        p = b.copy()
        for move in row["pv"]:
            p.push_uci(move)


@contextlib.contextmanager
def grader(cpu):
    import chess.engine
    with chess.engine.SimpleEngine.popen_uci(str(SF), creationflags=subprocess.CREATE_NO_WINDOW) as eng:
        assert "Stockfish 18" in eng.id["name"]
        k = ctypes.WinDLL("kernel32")
        k.OpenProcess.restype = ctypes.c_void_p
        h = ctypes.c_void_p(k.OpenProcess(0x200, False, eng.transport.get_pid()))
        try:
            assert h.value and k.SetProcessAffinityMask(h, ctypes.c_size_t(1 << cpu))
        finally:
            k.CloseHandle(h)
        eng.configure({"Threads": 1, "Hash": 32, "UCI_ShowWDL": True})
        yield eng


def disagreements(rows):
    return [r for r in rows if r["control"]["move"] != r["trial"]["move"]]


def judge(cpu):
    panel = cases()
    todo = disagreements([json.loads(s) for s in (R / "search.jsonl").read_text(encoding="utf8").splitlines()])
    with grader(cpu) as sf:
        for row in todo[CPUS.index(cpu)::len(CPUS)]:
            i = row["id"]
            path = RAW / "grades" / f"{i:03}.json"
            if path.exists():
                assert verify_record(path)["id"] == i
                continue
            b = board(panel[i])
            assert b.fen() == row["fen"]
            names = sorted({row[k]["move"] for k in ("control", "trial")})
            assert len(names) == 2
            values = {u: grade(sf, b, u) for u in names}
            persist(path, dict(id=i, cpu=cpu, fen=b.fen(), grades=values))
    print("Grades complete", cpu, flush=True)


def checked_grades(rows):
    panel = cases()
    out = []
    expected = disagreements(rows)
    assert len(list((RAW / "grades").glob("*.json"))) == len(expected)
    for j, row in enumerate(expected):
        i = row["id"]
        d = verify_record(RAW / "grades" / f"{i:03}.json")
        assert d["cpu"] == CPUS[j % len(CPUS)] and d["id"] == i and d["fen"] == row["fen"]
        b = board(panel[i])
        names = sorted({row[k]["move"] for k in ("control", "trial")})
        assert len(names) == 2 and names == sorted(d["grades"])
        for u, values in d["grades"].items():
            check_trace(b, u, values)
        out.append(d)
    return out


def many(tasks):
    if not tasks:
        return
    t = time.monotonic()
    with contextlib.ExitStack() as stack:
        jobs = []
        for task, cpu in tasks:
            log = stack.enter_context((RAW / f"{task}-{cpu}.log").open("a", encoding="utf8"))
            print("Starting", utc(), file=log, flush=True)
            cmd = [sys.executable, "-B", "-u", str(Path(__file__).resolve()), task, str(cpu)]
            jobs.append(subprocess.Popen(cmd, creationflags=subprocess.CREATE_NO_WINDOW, stdout=log, stderr=log))
        codes = [p.wait() for p in jobs]
    print(tasks, "seconds", round(time.monotonic() - t, 2), "exits", codes, flush=True)
    if any(codes):
        raise RuntimeError("see per-lane logs in raw")


@contextlib.contextmanager
def exclusive():
    import msvcrt
    with (R / "active.lock").open("a+b") as f:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def main():
    start = time.monotonic()
    check_lock()
    with exclusive():
        if (R / "verified.json").exists():
            raise RuntimeError("Already collected. Run analyse.py for offline verification.")
        for path in (RAW, RAW / "search", RAW / "grades"):
            path.mkdir(exist_ok=True)
        many([(kind, cpu) for kind, cpu in (("control", 0), ("trial", 2))
              if not (RAW / (kind + ".json")).exists()])
        missing = {CPUS[i % len(CPUS)] for i in range(N)
                   if not (RAW / "search" / f"{i:03}.json").exists()}
        many([("worker", cpu) for cpu in CPUS if cpu in missing or not (RAW / f"verify-{cpu}.json").exists()])
        rows, counts = checked_decisions()
        line_file(R / "search.jsonl", rows)
        need = disagreements(rows)
        print(len(rows), "cases,", len(need), "need grading", flush=True)
        pending = {CPUS[j % len(CPUS)] for j, row in enumerate(need)
                   if not (RAW / "grades" / f'{row["id"]:03}.json').exists()}
        many([("judge", cpu) for cpu in CPUS if cpu in pending])
        grades = checked_grades(rows)
        line_file(R / "grades.jsonl", grades)
        check_lock()
        files = sorted(p for p in RAW.rglob("*.json") if p.is_file())
        files += [R / "search.jsonl", R / "grades.jsonl", LOCK]
        verified = dict(completed=utc(), seconds_this_call=time.monotonic() - start, rows=len(rows),
                        changed=len(grades), passive=counts,
                        evidence={p.relative_to(R).as_posix(): sha(p) for p in files})
        persist(R / "verified.json", verified)
        print("verified", len(rows), len(grades), counts, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required, do not use -O")
    if len(sys.argv) == 1:
        main()
    else:
        task, cpu = sys.argv[1], int(sys.argv[2])
        config(cpu)
        if task in ("control", "trial"):
            release(task, cpu)
        elif task == "worker":
            worker(cpu)
        elif task == "judge":
            judge(cpu)
        else:
            raise ValueError(task)
