"""Recount the head-to-head and compare throughput on identical game prefixes."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import statistics

from runner import read_json, sha

root = Path(__file__).resolve().parent / "evidence"
summary = read_json(root / "SUMMARY.json")
plan = read_json(root / "plan.json")
assert summary["plan_sha256"] == sha(root / "plan.json")
blocks = defaultdict(list)
moves = defaultdict(list)
wdl = Counter()
termination = Counter()
outcomes_by_colour = defaultdict(Counter)

for lane in summary["lanes"]:
    path = root / f'cpu{lane["cpu"]}'
    verification = read_json(path / "verification.json")
    assert verification["hashes"] == lane["hashes"] == {file: sha(path / file) for file in lane["hashes"]}
    outcomes = {game["round"]: game for game in verification["games"]}
    with (path / "match.jsonl").open(encoding="utf-8") as stream:
        for row in map(json.loads, stream):
            if row["event"] == "move":
                assert row["failure"] is None and not row["response"].get("fallback")
                moves[row["pair"]].append(row)
            elif row["event"] == "game":
                game = outcomes[row["pair"]]
                assert row["result"] == game["result"] and len(moves[row["pair"]]) == row["played"]
                colour = "white" if game["white"] == "combined" else "black"
                score = game["score"]
                outcome = {0: "loss", .5: "draw", 1: "win"}[score]
                assert row["sage_score"] == score
                wdl[outcome] += 1
                outcomes_by_colour[colour][outcome] += 1
                termination[row["termination"]] += 1
                blocks[game["opening"]].append((game["round"], score))

assert sum(wdl.values()) == summary["games"] and wdl == summary["combined_wdl"]
assert termination == summary["terminations"]
assert len(blocks) == plan["openings_count"]
block_sign = Counter()
first_differences = []
throughput = []
rates_by_opening = {}
for opening, pair in blocks.items():
    (round_a, score_a), (round_b, score_b) = pair
    block_sign["up" if score_a + score_b > 1 else "down" if score_a + score_b < 1 else "tied"] += 1
    rates = []
    for left, right in zip(moves[round_a], moves[round_b]):
        assert left["request"]["fen"] == right["request"]["fen"] and left["engine"] != right["engine"]
        if left["response"]["move"] != right["response"]["move"]:
            first_differences.append(left["ply"])
            break
        old, new = (left, right) if left["engine"] == "pin" else (right, left)
        counts = [row["response"]["nodes"] for row in (old, new)]
        if (counts[0] and counts[0] == counts[1] and old["response"]["depth"] == new["response"]["depth"]
                and all(row["elapsed_ms"] >= 100 and not row["response"]["tablebase"] for row in (old, new))):
            rates.append(100 * (old["elapsed_ms"] / new["elapsed_ms"] - 1))
    else:
        assert len(moves[round_a]) == len(moves[round_b])
    if rates:
        throughput.extend(rates)
        rates_by_opening[opening] = dict(n=len(rates), median_nps_pct=statistics.median(rates))

print(json.dumps(dict(game_wdl=wdl, terminations=termination, openings=block_sign, by_colour=outcomes_by_colour,
                      phasing=dict(identical_game_sequences=len(blocks) - len(first_differences),
                                   median_first_different_absolute_ply=statistics.median(first_differences)),
                      exact_work=dict(comparisons=len(throughput), openings=len(rates_by_opening),
                                      median_nps_pct=statistics.median(throughput),
                                      opening_balanced_median_nps_pct=statistics.median(
                                          row["median_nps_pct"] for row in rates_by_opening.values()),
                                      by_opening=rates_by_opening)), indent=2))
