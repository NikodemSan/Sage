"""Read-only cross-check of archived match evidence and descriptive throughput."""

from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parent

def load(path):
    return json.loads(path.read_bytes())

def sha(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()

summary = load(root / "SUMMARY.json")
assert sha(root / "plan.json") == summary["plan_sha256"]
wdl = {arm: Counter() for arm in ("pin", "pawn-key")}
rates = {arm: [] for arm in wdl}
games = set()
fallbacks = failures = 0
for lane in summary["lanes"]:
    folder = root / f'cpu{lane["cpu"]}'
    verification = load(folder / "verification.json")
    for file, expected in lane["hashes"].items():
        assert sha(folder / file) == expected == verification["hashes"][file]
    raw_games = {}
    with (folder / "match.jsonl").open(encoding="utf-8") as stream:
        for row in map(json.loads, stream):
            if row["event"] == "game":
                assert row["pair"] not in games
                raw_games[row["pair"]] = row
                games.add(row["pair"])
            if row["event"] != "move":
                continue
            response = row["response"] or {}
            failures += row["failure"] is not None
            fallbacks += response.get("fallback", False)
            engine = row["engine"]
            if (engine in rates and not response.get("tablebase") and row["elapsed_ms"] >= 100
                    and response.get("nodes", 0) > 0):
                rates[engine].append(1000 * response["nodes"] / row["elapsed_ms"])
    assert len(raw_games) == len(verification["games"])
    for game in verification["games"]:
        row = raw_games[game["round"]]
        assert game["score"] == row["sage_score"]
        assert game["result"] == row["result"] and game["termination"] == row["termination"]
        outcome = {0: "loss", 0.5: "draw", 1: "win"}[row["sage_score"]]
        wdl[game["arm"]][outcome] += 1
assert wdl == summary["wdl"]
assert len(games) == summary["games"]
assert failures == fallbacks == 0
blocks = Counter()
for opening in summary["opening_scores"].values():
    delta = sum(opening["pawn-key"]) - sum(opening["pin"])
    blocks["up" if delta > 0 else "down" if delta < 0 else "tied"] += 1
print(json.dumps({
    "games": len(games),
    "lane_jsonl_and_pgn_hashes_verified": 2 * len(summary["lanes"]),
    "wdl": wdl,
    "move_failures": failures,
    "fallbacks": fallbacks,
    "opening_blocks": blocks,
    "median_nodes_per_wall_second": {k: median(v) for k, v in rates.items()},
    "moves_sampled": {k: len(v) for k, v in rates.items()},
    "relative_nodes_per_wall_second_pct": 100 * (median(rates["pawn-key"]) / median(rates["pin"]) - 1)
}, indent=2))
