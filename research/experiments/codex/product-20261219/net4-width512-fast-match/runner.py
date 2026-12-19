"""Frozen paired-color 512 search speed trial."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import ctypes
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import sys
import time
from zipfile import ZipFile

import chess
import chess.pgn
import numba
import numpy

from openings import LINES
import referee

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent / "Sage"
MODELS = {"control":ROOT.parent/"net4-width512/fast/run-4/epoch-4.npz","fast512":ROOT.parent/"net4-width512/fast/run-4/epoch-4.npz"}
ARMS = ("control", "fast512")
CPUS = (0, 2, 4, 6, 8, 10)
TC = {"initial_ms": 10000, "increment_ms": 100, "max_ply": 600}
IMPORT_MS = 30000
CHANGED = ("zboard.py","zsearch.py")
HARNESS = ("runner.py", "referee.py", "openings.py", "opening-audit.json", "select_starts.py", "launch_check.py", "MATCH.md", "prepare.py", "recount.py")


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
    paths = build_paths(scratch)
    original = subprocess.check_output(
        ["git", "-C", str(REPO), "archive", "--format=zip", referee.BASE, "sage_epyc"]
    )
    with ZipFile(io.BytesIO(original)) as archive:
        sources = []
        for entry in archive.namelist():
            source = Path(entry)
            assert source.parts[0] == "sage_epyc" and not source.is_absolute() and ".." not in source.parts
            if entry.endswith("/"):
                continue
            relative = source.relative_to("sage_epyc")
            target = paths["control"] / relative
            target.parent.mkdir(exist_ok=True, parents=True)
            content = archive.read(entry)
            if target.exists():
                assert target.read_bytes() == content
            else:
                with target.open("xb") as payload:
                    payload.write(content)
            sources.append(relative.as_posix())
    if not paths["fast512"].exists():
        shutil.copytree(paths["control"], paths["fast512"])
    for arm,path in paths.items():
        assert sha(MODELS[arm])==referee.NETWORKS[arm]
        shutil.copyfile(MODELS[arm],path/'weights.npz')
    fast=ROOT.parent/"net4-width512-fast"
    speed=read_json(ROOT/"assessment/speed-sha256.json")
    for tag,arm in (("k8","control"),("fast","fast512")):
        for file in ("zboard.py","zeval.py","zsearch.py","sl_spec.py","agent.py","zengine.py","weights.npz"):
            src=fast/tag/file
            assert sha(src)==speed[tag+"/"+file]
            dst=paths[arm]/file
            if tag=="fast" and file in CHANGED:
                shutil.copyfile(src,dst)
            elif file.endswith(".py"):
                assert dst.read_text(encoding="utf8")==src.read_text(encoding="utf8")
            else:
                assert sha(src)==sha(dst)
    fingerprints = {name:manifest(paths[name],sources) for name in ARMS}
    assert sorted(n for n in sources if fingerprints["control"][n]!=fingerprints["fast512"][n])==list(CHANGED)
    for name in ARMS:
        assert fingerprints[name]["weights.npz"]==referee.NETWORKS[name]
    report=read_json(ROOT/'assessment/verified.json')
    assert report['steps']==198144 and report['lock']==sha(ROOT/'assessment/ready.json')+'-epochs-4'
    for arm,tag in [('control','h512_812m'),('fast512','h512_812m')]:
        scores=report['scores'][tag]
        assert scores['exact']==scores['positions']==837 and scores['sha256']==referee.NETWORKS[arm]
    deltas=read_json(ROOT/'assessment/deltas.json')
    assert deltas['weights']==referee.NETWORKS['fast512'] and deltas['compared']['legal']==23859
    schedules = {str(cpu): [] for cpu in CPUS}
    positions = set()
    for index, (opening, line) in enumerate(LINES):
        board = chess.Board()
        for san in line.split():
            board.push_san(san)
        assert board.is_valid()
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
                "fen": board.fen(), "arm": "fast512", "white": white, "black": black,
            })
    assert len(positions)==len(set(name for name,line in LINES))==300
    for schedule in schedules.values():
        assert len(schedule)==len({(row["fen"],row["white"]) for row in schedule})==100
        assert Counter(row["white"] for row in schedule[::2])=={"control":25,"fast512":25}
    out.mkdir()
    json_file(out / "plan.json", {
        "question":"Does 512 with incremental pawn key and occupancy beat the original 512 at 10+0.1?",
        "source":{"sage_epyc":referee.BASE,"training_lock":sha(ROOT/"assessment/ready.json")},
        "diagnostics":{name:sha(ROOT/"assessment"/name) for name in ("verified.json","ready.json","deltas.json","deltas.py","plan.json","SUMMARY.json","speed-inputs.json","speed-summary.json","speed-sha256.json")},
        "weights": referee.NETWORKS, "files": fingerprints,
        "harness": {name: sha(ROOT / name) for name in HARNESS},
        "timing": TC, "import_limit_ms": IMPORT_MS, "lanes": CPUS, "threads": 1,
        "machine": "Local Windows, Ryzen 5 5600XT, 16 GB. Six separate physical cores. No competition container.",
        "dependencies": versions(), "openings_count": len(LINES), "games_planned": len(LINES) * 2,
        "schedule": schedules,
        "stop": "Fixed 600 games with no result-based early stop, unless a verified harness or infrastructure fault requires it.",
        "report": "All outcomes and forfeits, fast512 WDL and direct score, "
                  "20,000 fixed-seed bootstrap resamples over opening blocks. Any illegal, malformed or exceptional reply, init failure or wire "
                  "failure invalidates this strength screen. Clock flags remain reported outcomes. "
                  "Recommend extending evaluation if the fast512 score is at least 52% and the paired lower 95% bound exceeds 50%. Otherwise treat intervals crossing 50% as inconclusive. No automatic promotion.",
        "referee": "Public FEN-plus-time API. No evaluation adjudication. Threefold, 50-move, 600 absolute plies. "
                   "Workers restart for each game. Standard one-thread libraries and lane- and model-specific disk JIT cache. Identical budget adapter supplies 100 ms increment.",
    })


def validate(scratch, out):
    plan = read_json(out / "plan.json")
    assert plan["harness"] == {name: sha(ROOT / name) for name in HARNESS}
    assert plan["dependencies"] == versions()
    paths = build_paths(scratch)
    assert plan["weights"]==referee.NETWORKS
    assert all(sha(ROOT/"assessment"/n)==h for n,h in plan["diagnostics"].items())
    assert all(manifest(paths[name], entries) == entries for name, entries in plan["files"].items())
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
            assert ready == {"ready": True, "network": referee.NETWORKS[name]}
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


def run(scratch, out, cpu):
    pin(cpu)
    plan, paths = validate(scratch, out)
    lane = out / f"cpu{cpu}"
    lane.mkdir()
    with (lane / "match.jsonl").open("x", encoding="utf-8", newline="\n") as raw, (
        lane / "match.pgn"
    ).open("x", encoding="utf-8", newline="\n") as games:
        def record(**row):
            print(json.dumps(row, sort_keys=True, allow_nan=False), file=raw, flush=True)

        record(event="setup", cpu=cpu, plan_sha256=sha(out / "plan.json"), timing=plan["timing"],
               dependencies=versions(), pid=os.getpid())
        for game in plan["schedule"][str(cpu)]:
            names = {chess.WHITE: game["white"], chess.BLACK: game["black"]}
            print(f"Starting round {game['round']} {game['opening']} {game['white']} {game['black']}", flush=True)
            pgn, row = referee.play(argparse.Namespace(**plan["timing"]), paths, game["round"], names, game["fen"], record)
            pgn.headers["Opening"] = game["opening"]
            print(pgn, file=games, end="\n\n", flush=True)
            print(json.dumps(row, sort_keys=True), flush=True)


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


def verify(scratch, out, cpu):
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
        for game in plan["schedule"][str(cpu)]:
            accepted = {}
            for side in (chess.WHITE, chess.BLACK):
                color = chess.COLOR_NAMES[side]
                engine = game[color]
                row = next(rows)
                assert (row["event"], row["pair"], row["colour"], row["engine"]) == ("init", game["round"], color, engine)
                assert row["elapsed_ms"] >= 0
                ready = row["ready"] == {"ready": True, "network": plan["weights"][engine]}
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
            assert g["arm"]=="fast512" and {g["white"],g["black"]}==set(ARMS)
            score=g["score"]
            wdl[{None:"void",0:"loss",.5:"draw",1:"win"}[score]]+=1
            terms[g["termination"]]+=1
            blocks[g["opening"]].append(score)
    assert len(blocks)==plan["openings_count"] and all(len(x)==2 for x in blocks.values())
    assert sum(wdl.values())==plan["games_planned"]
    usable=not any(terms[k] for k in ("init_failure","wire_failure","illegal_move","malformed_move","engine_exception")) and not wdl["void"]
    result=dict(games=sum(wdl.values()),plan_sha256=sha(out/"plan.json"),usable_as_strength_screen=usable,
                fast512_wdl=wdl,terminations=terms,fast512_opening_scores=blocks,
                lanes=[{k:v for k,v in lane.items() if k!="games"} for lane in lanes])
    if usable:
        scores=[sum(pair)/2 for pair in blocks.values()]
        s=statistics.mean(scores)
        rng=random.Random(12122026)
        dist=sorted(sum(rng.choices(scores,k=len(scores)))/len(scores) for _ in range(20000))
        lo,hi=dist[500],dist[19499]
        result.update(fast512_fraction=s,paired_95_score=[lo,hi],descriptive_elo=elo(s),paired_95_elo=[elo(lo),elo(hi)],
                      cleared_screen=s>=.52 and lo>.50,pentanomial=[scores.count(i/4) for i in range(5)])
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("freeze", "smoke", "run", "verify", "summary"))
    parser.add_argument("path", type=Path)
    parser.add_argument("out", type=Path, nargs="?")
    parser.add_argument("cpu", type=int, nargs="?")
    args = parser.parse_args()
    if args.mode == "summary":
        summary(args.path)
    elif args.mode == "freeze":
        freeze(args.path, args.out)
    else:
        {"smoke": smoke, "run": run, "verify": verify}[args.mode](args.path, args.out, args.cpu)

