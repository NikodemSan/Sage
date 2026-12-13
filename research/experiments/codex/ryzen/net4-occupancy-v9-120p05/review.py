"""Read the raw paired v9 match and compare outcomes, clock use and search work."""

from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import mean, median

from runner import read_json, sha


ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
ARMS = ("pin", "faster")
LABEL = {0: "loss", 0.5: "draw", 1: "win"}


def usable_search(row):
    response = row["response"]
    return row["elapsed_ms"] >= 100 and response.get("nodes", 0) > 0 and not response.get("tablebase")


def nodes(row):
    return row["response"].get("nodes", 0)


def depth(row):
    return row["response"]["depth"]


def percent_change(old, new):
    return (new / old - 1) * 100


def analyse():
    plan = read_json(EVIDENCE / "plan.json")
    summary = read_json(EVIDENCE / "SUMMARY.json")
    assert summary["plan_sha256"] == sha(EVIDENCE / "plan.json")
    grouped = defaultdict(dict)
    totals = defaultdict(Counter)
    by_colour = defaultdict(lambda: defaultdict(Counter))
    terms = defaultdict(Counter)
    searches = defaultdict(list)
    by_game = {}
    imports = defaultdict(list)
    for lane in summary["lanes"]:
        cpu = lane["cpu"]
        folder = EVIDENCE / f"cpu{cpu}"
        verification = read_json(folder / "verification.json")
        assert lane["hashes"] == verification["hashes"] == {name: sha(folder / name) for name in lane["hashes"]}
        schedule = {g["round"]: g for g in plan["schedule"][str(cpu)]}
        verified = {g["round"]: g for g in verification["games"]}
        moves = defaultdict(list)
        with (folder / "match.jsonl").open(encoding="utf-8") as stream:
            for row in map(json.loads, stream):
                event = row["event"]
                if event == "init":
                    assert row["accepted"] and row["error"] is None
                    imports[row["engine"]].append(row["elapsed_ms"])
                elif event == "move":
                    assert row["failure"] is None and not row["response"].get("fallback")
                    moves[row["pair"]].append(row)
                elif event == "game":
                    number = row["pair"]
                    game = schedule[number]
                    arm = game["arm"]
                    score = row["sage_score"]
                    assert number not in by_game and score == verified[number]["score"]
                    assert row["result"] == verified[number]["result"] and len(moves[number]) == row["played"]
                    colour = "white" if game["white"] == arm else "black"
                    grouped[game["opening"], colour][arm] = number
                    totals[arm][LABEL[score]] += 1
                    by_colour[arm][colour][LABEL[score]] += 1
                    terms[arm][row["termination"]] += 1
                    all_moves = moves[number]
                    record = dict(opening=game["opening"], arm=arm, colour=colour, score=score,
                                  termination=row["termination"], plies=row["played"], moves=all_moves, cpu=cpu)
                    for engine, key in ((arm, "sage"), ("v9", "v9")):
                        engine_moves = [move for move in all_moves if move["engine"] == engine]
                        sample = [move for move in engine_moves if usable_search(move)]
                        searches[(arm, key)].extend(sample)
                        record[key] = dict(
                            clock_after_last_s=engine_moves[-1]["after_ms"] / 1000,
                            search_s=sum(move["elapsed_ms"] for move in engine_moves) / 1000,
                            nodes=sum(nodes(move) for move in engine_moves),
                            first_20_turns_nodes=sum(nodes(move) for move in engine_moves[:20]),
                            first_20_turns_s=sum(move["elapsed_ms"] for move in engine_moves[:20]) / 1000,
                            median_depth=median(map(depth, sample)) if sample else None,
                        )
                    if row["termination"] == "threefold_repetition":
                        scores = [move["response"]["score_cp"] for move in all_moves
                                  if move["engine"] == arm and move["response"].get("score_cp") is not None]
                        record["last_five_sage_scores_cp"] = scores[-5:]
                    by_game[number] = record

    assert dict(totals) == summary["wdl"] and dict(terms) == summary["terminations"]
    assert len(by_game) == summary["games"] and len(grouped) == 2 * plan["openings_count"]
    pairs = {}
    opening_deltas = defaultdict(float)
    all_rates = []
    rates_by_opening = defaultdict(list)
    first_moves = []
    matchup_changes = Counter()
    for (opening, colour), arms in grouped.items():
        old, new = (by_game[arms[arm]] for arm in ARMS)
        delta = new["score"] - old["score"]
        opening_deltas[opening] += delta / 2
        matchup_changes[(LABEL[old["score"]], LABEL[new["score"]])] += 1
        matched = []
        first = None
        for base, faster in zip(old["moves"], new["moves"]):
            assert base["request"]["fen"] == faster["request"]["fen"] and base["ply"] == faster["ply"]
            if base["response"]["move"] != faster["response"]["move"]:
                first = dict(ply=base["ply"], engine="v9" if base["engine"] == "v9" else "sage",
                             pin_move=base["response"]["move"], faster_move=faster["response"]["move"])
                first_moves.append(first)
                break
            if base["engine"] == "pin" and nodes(base) == nodes(faster) and depth(base) == depth(faster):
                if usable_search(base) and usable_search(faster):
                    compared = dict(ply=base["ply"], depth=depth(base), nodes=nodes(base),
                                    pin_ms=base["elapsed_ms"], faster_ms=faster["elapsed_ms"])
                    matched.append(compared)
        else:
            assert len(old["moves"]) == len(new["moves"])
        rates = [percent_change(row["faster_ms"], row["pin_ms"]) for row in matched]
        if rates:
            rates_by_opening[opening].extend(rates)
            all_rates.extend(rates)
        pairs.setdefault(opening, {})[colour] = dict(rounds=arms, score_delta=delta, first_divergence=first,
                                                    same_work=matched)
    assert abs(mean(opening_deltas.values()) - summary["paired_score_difference"]) < 1e-12

    search_stats = {}
    game_stats = {}
    for arm in ARMS:
        arm_games = [game for game in by_game.values() if game["arm"] == arm]
        game_stats[arm] = dict(median_plies=median(game["plies"] for game in arm_games))
        search_stats[arm] = {}
        for engine in ("sage", "v9"):
            sample = searches[arm, engine]
            search_stats[arm][engine] = dict(
                sampled_moves=len(sample), median_nodes_per_s=median(1000 * nodes(row) / row["elapsed_ms"] for row in sample),
                median_depth=median(map(depth, sample)), median_move_ms=median(row["elapsed_ms"] for row in sample),
                median_nodes_per_game=median(game[engine]["nodes"] for game in arm_games),
                median_first_20_turns_nodes=median(game[engine]["first_20_turns_nodes"] for game in arm_games
                                               if game["plies"] >= 40),
                median_first_20_turns_s=median(game[engine]["first_20_turns_s"] for game in arm_games
                                               if game["plies"] >= 40),
            )
            for label in LABEL.values():
                slice_ = [game for game in arm_games if LABEL[game["score"]] == label]
                game_stats[arm].setdefault(label, dict(games=len(slice_)))
                game_stats[arm][label][engine] = dict(
                    median_clock_after_last_s=median(game[engine]["clock_after_last_s"] for game in slice_),
                    clocks_at_least_15s=sum(game[engine]["clock_after_last_s"] >= 15 for game in slice_),
                )
    repetition = {}
    for arm in ARMS:
        game_scores = [game["last_five_sage_scores_cp"] for game in by_game.values()
                       if game["arm"] == arm and game["termination"] == "threefold_repetition"]
        repetition[arm] = dict(games=len(game_scores), median_last_score_cp=median(scores[-1] for scores in game_scores),
                               at_least_three_recent_scores_ge_80=sum(
                                   sum(score >= 80 for score in scores) >= 3 for scores in game_scores))
    leave_one_out = [mean(delta for other, delta in opening_deltas.items() if other != opening)
                     for opening in opening_deltas]
    return dict(
        plan_sha256=summary["plan_sha256"], summary_sha256=sha(EVIDENCE / "SUMMARY.json"),
        games=summary["games"], moves=sum(len(game.pop("moves")) for game in by_game.values()),
        repetition=repetition, by_colour=by_colour, by_game=by_game, game_stats=game_stats, search_stats=search_stats,
        opening_deltas=opening_deltas, leave_one_opening_out_range=[min(leave_one_out), max(leave_one_out)],
        paired_outcome_changes={f"{before}_to_{after}": count for (before, after), count in matchup_changes.items()},
        opening_change=Counter("up" if delta > 0 else "down" if delta < 0 else "same" for delta in opening_deltas.values()),
        same_colour_pairs=pairs,
        same_work=dict(count=len(all_rates), openings=len(rates_by_opening), median_nps_gain_pct=median(all_rates),
                       opening_balanced_median_nps_gain_pct=median(map(median, rates_by_opening.values()))),
        divergence=dict(pairs=len(first_moves), median_absolute_ply=median(row["ply"] for row in first_moves),
                        first_engine=Counter(row["engine"] for row in first_moves)),
        max_import_s={engine: max(samples) / 1000 for engine, samples in imports.items()},
    )


if __name__ == "__main__":
    print(json.dumps(analyse(), indent=2))
