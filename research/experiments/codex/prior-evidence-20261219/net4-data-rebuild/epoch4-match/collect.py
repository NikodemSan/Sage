"""Collect both computers' independent replay records and audit the frozen trial."""
from collections import Counter
from datetime import datetime, timezone
import json
import statistics
import time
from zipfile import ZipFile

from screen import ROOT, REMOTE, OUT, HOME, collect, link, runner, summarize, CPUS

EXPECTED_PLAN = "42c07bc75feb0506d2aa642fc37a7de529de96231bba1186d0d4d6aac67ca678"


def stats(streams):
    calls = []
    inits = []
    games = []
    for data in streams:
        for line in data.splitlines():
            row = json.loads(line)
            if row["event"] == "move":
                calls.append(row)
            elif row["event"] == "init":
                inits.append(row)
            elif row["event"] == "game":
                games.append(row)
    assert len(inits) == 2 * len(games)
    metrics = {}
    for engine in ("pin", "candidate"):
        moves = [row for row in calls if row["engine"] == engine]
        imports = [row for row in inits if row["engine"] == engine]
        searched = [row for row in moves if row["response"].get("nodes") and row["elapsed_ms"] > 0]
        metrics[engine] = {
            "imports": len(imports), "max_import_s": max(row["elapsed_ms"] for row in imports)/1000,
            "init_rejected": sum(not row["accepted"] for row in imports),
            "calls": len(moves), "failed_calls": sum(bool(row["failure"]) for row in moves),
            "fallbacks": sum(bool(row["response"].get("fallback")) for row in moves),
            "partials": sum(bool(row["response"].get("partial")) for row in moves),
            "min_pre_move_ms": min((row["before_ms"] for row in moves), default=None),
            "median_depth_searched": statistics.median(row["response"]["depth"] for row in searched) if searched else None,
            "search_nps": (1000 * sum(row["response"]["nodes"] for row in searched) /
                           sum(row["elapsed_ms"] for row in searched)) if searched else None,
        }
    return dict(metrics=metrics, games=games)


def audit(plan):
    assert link.digest(OUT / "plan.json") == EXPECTED_PLAN
    assert link.digest(ROOT / "screen.py") == plan["entry_sha256"]
    runner.validate(ROOT / "engines", OUT)
    streams = []
    outcomes = []
    for cpu in CPUS:
        lane = OUT / f"cpu{cpu}"
        verification = link.read_json(lane / "verification.json")
        assert verification["cpu"] == cpu
        assert verification["hashes"] == runner.manifest(lane, ["match.jsonl", "match.pgn"])
        assert len(verification["games"]) == 8
        for actual, scheduled in zip(verification["games"], plan["schedule"][str(cpu)]):
            assert all(actual[key] == value for key, value in scheduled.items())
        outcomes.extend(verification["games"])
        streams.append((lane / "match.jsonl").read_bytes())
    summary = summarize(outcomes)
    assert summary == link.read_json(OUT / "SUMMARY.json")
    desktop = stats(streams)
    remote_streams = []
    remote_games = []
    for identifier in plan["thinkpad_jobs"]:
        archive = REMOTE / (identifier + ".zip")
        receipt = link.read_json(REMOTE / (identifier + ".replay.json"))
        assert receipt["desktop_replay"] == "verified" and receipt["purpose"] == "match"
        assert receipt["evidence_sha256"] == link.digest(archive)
        with ZipFile(archive) as bundle:
            remote_streams.append(bundle.read("cpu0/match.jsonl"))
        remote_games.extend(receipt["outcomes"])
    laptop = stats(remote_streams)
    secondary = summarize(remote_games)
    assert secondary == link.read_json(REMOTE / "SUMMARY.json")
    assert len({g["fen"] for g in remote_games + outcomes}) == 28
    assert len({g["round"] for g in remote_games + outcomes}) == 56
    for machine, results in ((desktop, summary), (laptop, secondary)):
        assert Counter(g["termination"] for g in machine["games"]) == results["terminations"]
        machine["summary"] = results
        pairs = results.get("pair_scores", [])
        machine["pairs_ahead_level_behind"] = [sum(x > .5 for x in pairs), pairs.count(.5), sum(x < .5 for x in pairs)]
    link.publish_json(ROOT / "audit.json", dict(verified_utc=datetime.now(timezone.utc).isoformat(),
                      plan_sha256=EXPECTED_PLAN, desktop=desktop, thinkpad=laptop))


def monitor():
    plan = link.read_json(OUT / "plan.json")
    assert link.digest(OUT / "plan.json") == EXPECTED_PLAN
    previous = 0
    deadline = time.monotonic() + 90 * 60
    while time.monotonic() < deadline:
        status = link.read_json(OUT / "job-status.json")
        if status["status"] == "failed":
            raise RuntimeError(status)
        arrived = 0
        for identifier in plan["thinkpad_jobs"]:
            receipt = HOME / "results" / (identifier + ".json")
            if receipt.exists():
                if link.read_json(receipt)["status"] == "failed":
                    raise RuntimeError(link.read_json(receipt))
                arrived += int(receipt.with_suffix(".zip").exists())
        if arrived > previous:
            collect(plan)
            print(datetime.now(timezone.utc).isoformat(), "pairs received", arrived, flush=True)
            previous = arrived
        if status["status"] == "verified" and arrived == len(plan["thinkpad_jobs"]):
            audit(plan)
            print("Complete. See audit.json.", flush=True)
            return
        time.sleep(15)
    raise TimeoutError("Missing desktop completion or ThinkPad returns after 90 minutes.")


if __name__ == "__main__":
    monitor()
