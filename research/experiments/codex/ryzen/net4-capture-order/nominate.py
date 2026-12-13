"""Nominate root captures from saved losses and verify their move-picker class."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile


PIN = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET = "e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6"
STOCKFISH = "c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911"
CPUS = (0, 2, 4, 6, 8, 10)
ROOT = Path(__file__).resolve().parent


def write(name, value):
    (ROOT / name).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def read(name):
    return json.loads((ROOT / name).read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def cpu_pin(cpu):
    if not ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.c_size_t(1 << cpu)):
        raise ctypes.WinError()


def source_files():
    path = ROOT / "engine-pin"
    return {p.name: digest(p) for p in path.iterdir() if p.suffix in (".py", ".npz")}


def prepare(repo, stockfish):
    import chess

    assert digest(stockfish) == STOCKFISH
    source = ROOT / "engine-pin"
    source.mkdir()
    (ROOT / "raw").mkdir()
    blob = subprocess.check_output(["git", "-C", str(repo), "archive", "--format=zip", PIN, "sage_epyc"])
    with ZipFile(io.BytesIO(blob)) as archive:
        for name in archive.namelist():
            path = Path(name)
            if len(path.parts) == 2 and path.suffix in (".py", ".npz"):
                (source / path.name).write_bytes(archive.read(name))
    assert digest(source / "weights.npz") == NET
    data = repo / "analysis/mistakes.csv"
    with data.open(newline="", encoding="utf-8") as stream:
        candidates = []
        for row in csv.DictReader(stream):
            if (row["tag"] != "sf_v4_ft" or row["who"] != "sage" or row["kind"] != "decisive"
                    or not (-100 < int(row["pre_cp"]) <= 250) or int(row["loss"]) < 100):
                continue
            board = chess.Board(row["fen"])
            assert board.is_valid()
            assert all(chess.Move.from_uci(row[key]) in board.legal_moves for key in ("sf_best", "uci"))
            if board.legal_moves.count() > 1:
                candidates.append(dict(
                    game=int(row["idx"]), fen=row["fen"], phase=row["phase"], played=row["uci"],
                    archived_best=row["sf_best"], archived_pre_cp=int(row["pre_cp"]),
                    archived_loss=int(row["loss"]), archived_pv=row["pre_pv"].split(),
                    legal_count=board.legal_moves.count()))
    assert len({row["game"] for row in candidates}) == len(candidates)
    assert len({chess.Board(row["fen"]).board_fen() for row in candidates}) == len(candidates)
    write("cases.json", candidates)
    write("plan.json", dict(
        source=PIN, net=NET, engine=source_files(), archive_csv=digest(data), cases=digest(ROOT / "cases.json"),
        stockfish_binary=STOCKFISH, stockfish_depths=[20, 22], threads=1, oracle_hash_mib=64, cpus=CPUS,
        sage_depth=18, sage_mode="cold, rescue excluded, ordinary search semantics",
        nomination="Either archived Stockfish best or fresh unrestricted Stockfish D20 best",
        trace_sample="All nominations demotable by the Sage picker and other capture nominations as controls",
        stable_regret_cp=100,
        opportunity_gate="Two additional independent cases with a stable >=100 cp loss, a truly demoted "
                         "capture searched after half the legal root moves, and no full-depth search in final "
                         "aspiration pass. Ask for order-only evidence before general engine changes."))
    print(f"Selected {len(candidates)} decisive positions.", flush=True)


def oracle_score(engine, board, depth, root_move=None):
    import chess
    import chess.engine

    engine.configure({"Clear Hash": None})
    info = engine.analyse(board, chess.engine.Limit(depth=depth),
                          root_moves=[chess.Move.from_uci(root_move)] if root_move else None)
    assert info["depth"] == depth and not (info.get("upperbound") or info.get("lowerbound"))
    score = info["score"].pov(board.turn)
    pv = [move.uci() for move in info["pv"]]
    assert not root_move or pv[0] == root_move
    return dict(move=pv[0], cp=score.score(mate_score=10000), mate=score.mate(),
                nodes=info["nodes"], pv=pv, depth=depth)


def nomination_lane(stockfish, lane):
    import chess
    import chess.engine

    cpu_pin(CPUS[lane])
    cases = read("cases.json")[lane::len(CPUS)]
    with chess.engine.SimpleEngine.popen_uci(str(stockfish), cwd=stockfish.parent, timeout=90) as engine:
        engine.configure({"Threads": 1, "Hash": 64})
        results = {case["game"]: oracle_score(engine, chess.Board(case["fen"]), 20) for case in cases}
    write(f"raw/nomination-{lane}.json", results)


def nominate(stockfish):
    assert digest(stockfish) == STOCKFISH
    with ProcessPoolExecutor(max_workers=len(CPUS)) as pool:
        jobs = [pool.submit(nomination_lane, stockfish, lane) for lane in range(len(CPUS))]
        for handle in jobs:
            handle.result()


def clean_environment(engine_dir):
    for key in tuple(os.environ):
        if key.upper().startswith("SAGE_"):
            del os.environ[key]
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["SAGE_NUMBA_CACHE"] = "1"
    os.environ["NUMBA_CACHE_DIR"] = str(engine_dir / "__numba_cache__")
    sys.path.insert(0, str(engine_dir))


def classify():
    import chess
    import numpy as np

    assert read("plan.json")["engine"] == source_files()
    clean_environment(ROOT / "engine-pin")
    import zboard as zb
    import zsearch as zs

    nomination = {int(game): result for lane in range(len(CPUS))
                  for game, result in read(f"raw/nomination-{lane}.json").items()}
    cases = read("cases.json")
    assert len(nomination) == len(cases)
    buf = np.zeros(256, dtype=np.int32)
    scratch = np.zeros(128, dtype=np.int32)
    result = []
    for case in cases:
        game, fen = case["game"], case["fen"]
        bd, st, _, _ = zb.new_state()
        zb.set_fen(bd, st, fen)
        n = zb.gen_moves(bd, st, buf, False)
        moves = {zb.move_to_uci(int(code)): int(code) for code in buf[:n]}
        board = chess.Board(fen)
        fresh = nomination[game]
        records = {}
        for uci in dict.fromkeys((case["archived_best"], fresh["move"])):
            move = chess.Move.from_uci(uci)
            assert move in board.legal_moves
            capture = board.is_capture(move)
            code = moves[uci]
            attacker_value = int(zb.PIECE_VAL[bd[code & zb.M_FROM]])
            victim_value = int(zb.PIECE_VAL[bd[(code & zb.M_TO) >> 7]])
            see_nonnegative = bool(zs.see_ge(bd, code, 0, scratch)) if capture else None
            demotable = (capture and not move.promotion and victim_value > 0
                         and attacker_value > victim_value and not see_nonnegative)
            see = None
            if capture:
                low, high = -20000, 20000
                assert zs.see_ge(bd, code, low, scratch)
                assert not zs.see_ge(bd, code, high, scratch)
                while high - low > 1:
                    mid = (low + high) // 2
                    if zs.see_ge(bd, code, mid, scratch):
                        low = mid
                    else:
                        high = mid
                see = low
            records[uci] = dict(san=board.san(move), code=code, capture=capture, gives_check=board.gives_check(move),
                                attacker_value=attacker_value, victim_value=victim_value,
                                see_nonnegative=see_nonnegative, see_threshold=see, demotable=demotable)
        result.append(dict(**case, fresh=fresh, nominations=records))
    write("classification.json", result)
    for case in result:
        for move, record in case["nominations"].items():
            if record["demotable"]:
                print(case["game"], record["san"], move, record["see_threshold"],
                      "archive", case["archived_best"], "fresh", case["fresh"]["move"], flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "nominate", "classify"))
    parser.add_argument("paths", type=Path, nargs="*")
    args = parser.parse_args()
    paths = [p.resolve() for p in args.paths]
    if args.action == "prepare":
        prepare(*paths)
    elif args.action == "nominate":
        nominate(*paths)
    else:
        classify()


if __name__ == "__main__":
    main()
