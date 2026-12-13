"""Summarize observed capture demotion, root search depth, and oracle regret."""

from collections import Counter

from nominate import CPUS, read, write
from trace_captures import traces


def bucket(nomination, edge):
    if edge["tt_move"] == nomination["code"]:
        return "hash"
    if nomination["demotable"]:
        assert edge["move_score"] == -50000000 + 100*nomination["victim_value"]
        return "demoted"
    return "ordinary"


def main():
    cases = read("classification.json")
    raw = traces()
    oracle = {int(game): grades for lane in range(len(CPUS))
              for game, grades in read(f"raw/grades-{lane}.json").items()}
    rows = []
    for case in cases:
        game, legal = case["game"], case["legal_count"]
        for uci, nomination in case["nominations"].items():
            if not nomination["capture"]:
                continue
            observed = raw[game]
            current = observed["move"]
            final = [edge for edge in observed["passes"][-1]["edges"] if edge["move"] == uci]
            final_depth = observed["depth"]
            assert observed["passes"][-1]["iteration"] == final_depth
            final_depth_passes = [p for p in observed["passes"] if p["iteration"] == final_depth]
            stages = Counter(edge["stage"] for p in final_depth_passes for edge in p["edges"] if edge["move"] == uci)
            selected_before = [r["depth"] for r in observed["iterations"] if r["move"] == uci and r["depth"] < 18]
            if current == uci:
                delta = [0, 0]
                nominated_cp = None
            else:
                delta = [oracle[game][uci][str(d)]["cp"] - oracle[game][current][str(d)]["cp"] for d in (20, 22)]
                nominated_cp = [oracle[game][uci][str(d)]["cp"] for d in (20, 22)]
            only_reduced = (bool(final) and all(edge["stage"] == 0 and edge["child_depth"] < edge["full_depth"]
                                                and edge["score"] <= edge["alpha"] for edge in final))
            qualified = (final_depth == 18 and min(delta) >= 100 and only_reduced and final[0]["rank"] * 2 > legal
                         and bucket(nomination, final[0]) == "demoted")
            for edge in final:
                edge["bucket"] = bucket(nomination, edge)
            rows.append(dict(
                game=game, legal_count=legal, nominated=uci, san=nomination["san"], play_from_archive=case["played"],
                see_threshold=nomination["see_threshold"], demotable=nomination["demotable"],
                archived=case["archived_best"] == uci, fresh=case["fresh"]["move"] == uci,
                ordinary_move=current, ordinary_depth=final_depth, delta_cp=delta, nominated_cp=nominated_cp,
                earlier_lead_depths=selected_before, last=final, only_reduced=only_reduced,
                final_iteration_stages=stages, analogous=qualified))
    counts = {}
    for key, pick in (("archive", lambda r: r["archived_best"]), ("fresh", lambda r: r["fresh"]["move"])):
        counts[key] = dict(
            capture=sum(r["nominations"][pick(r)]["capture"] for r in cases),
            demotable=sum(r["nominations"][pick(r)]["demotable"] for r in cases))
    new_hits = [r["game"] for r in rows if r["analogous"] and r["game"] != 283]
    payload = dict(
        total_case_count=len(cases), verified_trace_matches=len(raw), nominations=counts,
        opportunity_gate_met=len(set(new_hits)) >= 2, new_hits=new_hits,
        rows=rows)
    write("SUMMARY.json", payload)
    print({k: v for k, v in payload.items() if k != "rows"})
    for row in rows:
        calls = [(e["rank"], e["stage"], e["child_depth"], e["full_depth"], e["score"], e["alpha"], e["bucket"])
                 for e in row["last"]]
        print(row["game"], row["san"], "SEE", row["see_threshold"], row["ordinary_move"], row["delta_cp"],
              "target cp", row["nominated_cp"], "last edges", calls, "legal", row["legal_count"],
              "other depth passes", row["final_iteration_stages"], "led", row["earlier_lead_depths"])


if __name__ == "__main__":
    main()
