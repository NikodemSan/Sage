"""Frozen paired-colour test with independently pinned arms."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import shutil
import statistics
import sys
import time

import chess
import chess.pgn
import numba
import numpy

from openings import LINES as PANEL
import referee
import checkpoints as cp

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent.parent
SPEC = json.loads((ROOT/"spec.json").read_bytes())
PINS = json.loads((ROOT/"pins.json").read_bytes())
ARMS = ("control", "trial")
CPUS = (0, 2, 4, 6, 8, 10)
TC = {'initial_ms': 120000, 'increment_ms': 500, 'max_ply': 600}
IMPORT_MS = 30000
CHANGED = ('weights.npz', 'zboard.py', 'zengine.py', 'zeval.py', 'zpaired.py', 'zsearch.py',)
HALF = SPEC['half']
assert HALF==0
LINE_IDS = SPEC['indices']
assert len(LINE_IDS)==180 and len(set(LINE_IDS))==180 and len(PANEL)==180
LINES = [PANEL[i] for i in LINE_IDS]
HARNESS = ("runner.py", "referee.py", "openings.py", "opening-audit.json", "order.json", "qualification.json", "launch_check.py", "MATCH.md", "prepare.py", "combine.py", "spec.json", "pins.json", "recount.py", "session.py", "checkpoints.py")


def json_file(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def read_json(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pin(cpu):
    os.environ["SAGE_STAGE2_LANE"] = str(cpu)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.SetProcessAffinityMask.argtypes = (ctypes.c_void_p, ctypes.c_size_t)
    if not kernel.SetProcessAffinityMask(ctypes.c_void_p(-1), 1 << cpu):
        raise ctypes.WinError(ctypes.get_last_error())


def build_paths(scratch):
    return {arm:scratch/arm for arm in ARMS}


def versions():
    return {"python": sys.version, "numpy": numpy.__version__, "numba": numba.__version__,
            "chess": chess.__version__, "platform": sys.platform}


def manifest(directory, paths):
    return {name: sha(directory / name) for name in sorted(paths)}


def freeze(scratch, out):
    assert not scratch.exists() and not out.exists()
    paths = build_paths(scratch)
    assert sorted(set(PINS['trial'])-set(PINS['control']))==[]
    for arm,path in paths.items():
        source=DATA/'sage-ryzen-mainout' if arm=='control' else DATA/'net4-product-pawn-check'/'staging/cold-trial-12'
        for f,h in PINS[arm].items():
            src=source/f
            assert src.resolve().is_relative_to(DATA) and sha(src)==h
            dst=path/f
            assert dst.resolve().is_relative_to(path.resolve()) and not dst.exists()
            dst.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(src,dst)
            assert sha(dst)==h
        assert sum((path/f).stat().st_size for f in PINS[arm])<50_000_000
    fingerprints = {name:manifest(paths[name],PINS[name]) for name in ARMS}
    assert sorted(n for n in PINS["trial"] if fingerprints["control"].get(n)!=fingerprints["trial"][n])==list(CHANGED)
    for name in ARMS:
        assert fingerprints[name]["weights.npz"]==referee.NETWORKS[name]
    audit=read_json(ROOT/'opening-audit.json')
    panel={x['fen'] for x in audit['audit'] if x['selected']}
    assert len(panel)==len(PANEL)
    assert LINE_IDS==read_json(ROOT/'order.json')['indices']
    schedules = {str(cpu): [] for cpu in CPUS}
    positions = set()
    for index, (opening, line) in enumerate(LINES):
        board = chess.Board()
        for san in line.split():
            board.push_san(san)
        assert board.is_valid() and board.fen() in panel
        key = tuple(board.fen().split()[:4])
        assert key not in positions
        positions.add(key)
        lane = index % len(CPUS)
        block = index // len(CPUS)
        assert board.ply()==16 and not board.is_game_over(claim_draw=True)
        for offset in (0,1):
            white,black=ARMS if (block+lane+offset)%2 else ARMS[::-1]
            schedules[str(CPUS[lane])].append({
                "round": index * 2 + offset + 1, "opening": opening, "san": line,
                "fen": board.fen(), "arm": "trial", "white": white, "black": black,
            })
    assert len(positions)==len(set(name for name,line in LINES))==180
    for schedule in schedules.values():
        assert len(schedule)==len({(row["fen"],row["white"]) for row in schedule})==60
        assert sorted(Counter(row['white'] for row in schedule[::2]).values())==[15,15]
    out.mkdir()
    json_file(out / "plan.json", {
        "question": SPEC["question"],
        "source":{"main":referee.BASE,"arms":SPEC["arms"],"pins":PINS},
        "diagnostics":SPEC["checks"],"half":HALF,"indices":LINE_IDS,
        "weights": referee.NETWORKS, "files": fingerprints,
        "harness": {name: sha(ROOT / name) for name in HARNESS},
        "timing": TC, "import_limit_ms": IMPORT_MS, "lanes": CPUS, "threads": 1,
        "machine": "Local Windows, Ryzen 5 5600XT, 16 GB. Six separate physical cores. No competition container.",
        "dependencies": versions(), "openings_count": len(LINES), "games_planned": len(LINES) * 2,
        "schedule": schedules,
        "stop": "All 180 paired starts. No interim decision or substitution. Allow requested pauses only after whole pairs with a verified checkpoint. Any technical issue blocks qualification.",
        "report": "Use combine.py on eligible games. Require zero technical failures and no fallback. "
                  "Require all 360 games, at least 183 points and inclusive one-sided opening-pair randomization p <= 0.025.",
        "referee": "Public FEN-plus-time API. No evaluation adjudication. Threefold, 50-move, 600 absolute plies. "
                   "Workers restart for each game. Standard one-thread libraries and lane- and model-specific disk JIT cache. Native get_move for each with 500 ms increment.",
    })


def validate(scratch, out):
    plan = read_json(out / "plan.json")
    assert plan["harness"] == {name: sha(ROOT / name) for name in HARNESS}
    assert plan["dependencies"] == versions()
    paths = build_paths(scratch)
    assert plan["weights"]==referee.NETWORKS
    assert all(sha(DATA/"net4-product-pawn-check"/n)==h for n,h in plan["diagnostics"].items())
    assert all(manifest(paths[name], entries) == entries for name, entries in plan["files"].items())
    assert plan["source"]["pins"]==PINS and plan["timing"]==TC
    for name,path in paths.items():
        assert not (path/"params.json").exists()
        assert {f.name for f in path.glob("*.py")} == {x for x in PINS[name] if x.endswith(".py")}
    return plan, paths


def smoke(scratch, out, cpu):
    pin(cpu)
    plan, paths = validate(scratch, out)
    order = ARMS if plan["lanes"].index(cpu)%2 else ARMS[::-1]
    fen = plan["schedule"][str(cpu)][0]["fen"]
    replies = []
    imports = {}
    with ExitStack() as cleanup:
        active = {}
        for name in order:
            start = time.perf_counter()
            agent = referee.Agent(paths[name], TC["increment_ms"])
            cleanup.callback(agent.close)
            ready = agent.receive(IMPORT_MS / 1000 - (time.perf_counter() - start))
            elapsed = (time.perf_counter() - start) * 1000
            assert ready == referee.ready_for(name)
            assert elapsed <= IMPORT_MS
            imports[name] = elapsed
            active[name] = agent
            print(f"{cpu} {name} imported in {elapsed:.1f} ms", flush=True)
        for name, agent in active.items():
            budget = 1500
            agent.process.stdin.write(json.dumps({"fen": fen, "time_left_ms": budget}) + "\n")
            agent.process.stdin.flush()
            response = agent.receive(4)
            move, error = referee.reply_move(chess.Board(fen), response, 0, budget)
            assert error is None and move is not None and not response.get("fallback"), response
            replies.append({"engine": name, "reply": response})
    json_file(out / f"preflight-cpu{cpu}.json", {"cpu": cpu, "imports_ms": imports, "fen": fen, "replies": replies})


def run(scratch, out, cpu, segment):
    pin(cpu)
    plan, paths = validate(scratch, out)
    lane = out / f"cpu{cpu}"
    start = 0
    if segment:
        row = read_json(cp.seal_file(out,segment-1))['lanes'][str(cpu)]
        assert row == cp.progress(out,plan,cpu)
        start = row['games']
    else:
        lane.mkdir()
    mode = "a" if segment else "x"
    schedule = plan["schedule"][str(cpu)]
    assert start%2==0 and start<len(schedule)
    with (lane / "match.jsonl").open(mode, encoding="utf-8", newline="\n") as raw, (
        lane / "match.pgn"
    ).open(mode, encoding="utf-8", newline="\n") as games:
        def record(**row):
            print(json.dumps(row, sort_keys=True, allow_nan=False), file=raw, flush=True)

        if not segment:
            record(event="setup", cpu=cpu, plan_sha256=sha(out / "plan.json"), timing=plan["timing"],
                   dependencies=versions(), pid=os.getpid())
        for index, game in enumerate(schedule[start:],start+1):
            names = {chess.WHITE: game["white"], chess.BLACK: game["black"]}
            print(f"Starting round {game['round']} {game['opening']} {game['white']} {game['black']}", flush=True)
            pgn, row = referee.play(argparse.Namespace(**plan["timing"]), paths, game["round"], names, game["fen"], record)
            pgn.headers["Opening"] = game["opening"]
            print(pgn, file=games, end="\n\n", flush=True)
            print('Completed round', game['round'], flush=True)
            if index%2==0 and cp.request_path(out,segment).is_file():
                for stream in (raw,games):
                    stream.flush()
                    os.fsync(stream.fileno())
                break


def points(result, sage_white):
    return {"1-0": float(sage_white), "0-1": float(not sage_white), "1/2-1/2": 0.5, "void": None}[result]


def read_moves(rows, game, setup, accepted, metrics):
    clocks = dict.fromkeys(chess.COLORS, float(setup["timing"]["initial_ms"]))
    board = chess.Board(game["fen"])
    failure = None
    row = next(rows)
    while row["event"] == "move":
        assert all(accepted.values()) and failure is None and referee.end(board, setup["timing"]["max_ply"]) is None
        side = chess.COLOR_NAMES[board.turn]
        assert (row["pair"], row["white"], row["ply"], row["side"], row["engine"]) == (
            game["round"], game["white"], board.ply(), side, game[side])
        before = clocks[board.turn]
        assert row["before_ms"] == before and row["elapsed_ms"] >= 0
        assert row["request"] == {"fen": board.fen(), "time_left_ms": int(before)}
        response = row["response"]
        move, failure = referee.reply_move(board, response, row["elapsed_ms"], before)
        if not response and row["failure"] in ("flag", "wire_failure"):
            move, failure = None, row["failure"]
        assert row["failure"] == failure
        after = before - row["elapsed_ms"]
        metric = metrics[row["engine"]]
        metric["calls"] += 1
        metric["max_call_ms"] = max(metric["max_call_ms"], row["elapsed_ms"])
        if failure:
            metric[failure] += 1
        if move is not None:
            metric["fallbacks"] += bool(response.get("fallback"))
            metric["tablebase_hits"] += bool(response.get("tablebase"))
            after += setup["timing"]["increment_ms"]
        clocks[board.turn] = after
        assert math.isclose(after, row["after_ms"], abs_tol=1e-8)
        if move is not None:
            board.push(move)
        row = next(rows)
    return board, row, failure


def verify(scratch, out, cpu, partial=False):
    pin(cpu)
    plan, _ = validate(scratch, out)
    lane = out / f"cpu{cpu}"
    metrics = defaultdict(Counter)
    outcomes = []
    with (lane / "match.jsonl").open(encoding="utf-8") as raw, (lane / "match.pgn").open(encoding="utf-8") as pgns:
        rows = map(json.loads, raw)
        setup = next(rows)
        assert (setup["event"], setup["cpu"], setup["plan_sha256"], setup["timing"], setup["dependencies"]) == (
            "setup", cpu, sha(out / "plan.json"), plan["timing"], plan["dependencies"])
        schedule=plan["schedule"][str(cpu)]
        if partial:
            progress=cp.progress(out,plan,cpu)
            schedule=schedule[:progress['games']]
        for game in schedule:
            accepted = {}
            for side in (chess.WHITE, chess.BLACK):
                color = chess.COLOR_NAMES[side]
                engine = game[color]
                row = next(rows)
                assert (row["event"], row["pair"], row["colour"], row["engine"]) == ("init", game["round"], color, engine)
                assert row["elapsed_ms"] >= 0
                ready = row["ready"] == referee.ready_for(engine)
                accepted[side] = ready and row["error"] is None and row["elapsed_ms"] <= plan["import_limit_ms"]
                assert row["accepted"] == accepted[side]
                metrics[engine]["init_failures"] += not accepted[side]
                metrics[engine]["imports"] += 1
                metrics[engine]["init_max_ms"] = max(metrics[engine]["init_max_ms"], row["elapsed_ms"])
            board, row, failure = read_moves(rows, game, setup, accepted, metrics)
            assert (row["event"], row["pair"], row["fen"], row["white"], row["black"]) == (
                "game", game["round"], game["fen"], game["white"], game["black"])
            assert (row["played"], row["absolute_ply"]) == (len(board.move_stack), board.ply())
            if not all(accepted.values()):
                result = "void" if not any(accepted.values()) else ("1-0" if accepted[chess.WHITE] else "0-1")
                expected = result, "init_failure"
            elif failure:
                expected = referee.loss(board, board.turn, failure), failure
            else:
                expected = referee.end(board, setup["timing"]["max_ply"])
            assert (row["result"], row["termination"]) == expected
            if partial:
                assert failure is None and all(accepted.values())
            score = points(row["result"], game["white"] == game["arm"])
            assert row["sage_score"] == score
            pgn = chess.pgn.read_game(pgns)
            assert pgn and not pgn.errors and pgn.board().fen() == chess.Board(game["fen"]).fen()
            assert (pgn.headers["Round"], pgn.headers["White"], pgn.headers["Black"], pgn.headers["Opening"]) == (
                str(game["round"]), game["white"], game["black"], game["opening"])
            assert pgn.headers["Termination"] == row["termination"]
            assert pgn.headers["Result"] == ("*" if row["result"] == "void" else row["result"])
            assert list(pgn.mainline_moves()) == board.move_stack
            outcomes.append({**game, "score": score, "result": row["result"], "termination": row["termination"]})
        assert next(rows, None) is None and chess.pgn.read_game(pgns) is None
    if partial:
        assert not any(m['fallbacks'] for m in metrics.values())
        print(json.dumps(progress))
        return
    print(json.dumps({"cpu": cpu, "games": outcomes, "metrics": metrics,
                      "hashes": {name: sha(lane / name) for name in ("match.jsonl", "match.pgn")}}, sort_keys=True))


def elo(score):
    return 400 * math.log10(score / (1 - score)) if 0 < score < 1 else None


def summary(out):
    plan = read_json(out / "plan.json")
    lanes = [read_json(out / f"cpu{cpu}" / "verification.json") for cpu in plan["lanes"]]
    blocks = defaultdict(list)
    wdl,terms=Counter(),Counter()
    for lane in lanes:
        expected=plan["schedule"][str(lane["cpu"])]
        assert len(lane["games"])==len(expected)
        for g,scheduled in zip(lane["games"],expected):
            assert all(g[k]==v for k,v in scheduled.items())
            assert g["arm"]=="trial" and {g["white"],g["black"]}==set(ARMS)
            score=g["score"]
            wdl[{None:"void",0:"loss",.5:"draw",1:"win"}[score]]+=1
            terms[g["termination"]]+=1
            blocks[g["opening"]].append(score)
    assert len(blocks)==plan["openings_count"] and all(len(x)==2 for x in blocks.values())
    assert sum(wdl.values())==plan["games_planned"]
    usable=not any(terms[k] for k in ("init_failure","wire_failure","illegal_move","malformed_move","engine_exception")) and not wdl["void"]
    usable=usable and not terms["flag"] and not any(m.get('fallbacks',0) for lane in lanes for m in lane['metrics'].values())
    result=dict(games=sum(wdl.values()),plan_sha256=sha(out/"plan.json"),usable_as_strength_screen=usable,
                trial_wdl=wdl,terminations=terms,trial_opening_scores=blocks,
                lanes=[{k:v for k,v in lane.items() if k!="games"} for lane in lanes])
    if usable:
        scores=[sum(pair)/2 for pair in blocks.values()]
        s=statistics.mean(scores)
        result.update(trial_fraction=s,descriptive_elo=elo(s),pentanomial=[scores.count(i/4) for i in range(5)])
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("freeze", "smoke", "run", "verify", "summary", "prefix"))
    parser.add_argument("path", type=Path)
    parser.add_argument("out", type=Path, nargs="?")
    parser.add_argument("cpu", type=int, nargs="?")
    parser.add_argument("--segment", type=int, default=0)
    args = parser.parse_args()
    if args.mode == "summary":
        summary(args.path)
    elif args.mode == "freeze":
        freeze(args.path, args.out)
    elif args.mode == "prefix":
        verify(args.path,args.out,args.cpu,True)
    elif args.mode == "run":
        run(args.path,args.out,args.cpu,args.segment)
    else:
        {"smoke": smoke, "verify": verify}[args.mode](args.path, args.out, args.cpu)
