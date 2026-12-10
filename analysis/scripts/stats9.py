import json, csv, collections, statistics as st
G = json.load(open("pass1.json")); GS = json.load(open("games_summary.json"))
D = [g for g in GS if g["sage_score"] == .5]
print("draws", len(D), "max_adv>=150:", sum(1 for g in D if g["max_adv"] >= 150), ">=100:", sum(1 for g in D if g["max_adv"] >= 100), ">=300:", sum(1 for g in D if g["max_adv"] >= 300))
# sustained: >=3 Sage positions >=150
gm = {(g["tag"], g["idx"]): g for g in G}
sus = []
for g in D:
    gg = gm[(g["tag"], g["idx"])]
    n = sum(1 for m in gg["moves"] if m["sage"] and m["before"] >= 150)
    if n >= 3: sus.append((g, n))
print("sustained>=3 moves at >=150:", len(sus), "terminations", collections.Counter(g["term"] for g, _ in sus))
# same for taha: games drawn where taha was >=150 for >=3 moves (taha pov = -sage)
sus_t = 0
for g in D:
    gg = gm[(g["tag"], g["idx"])]
    n = sum(1 for m in gg["moves"] if (not m["sage"]) and m["before"] >= 150)
    if n >= 3: sus_t += 1
print("drawn games where taha had >=150 for >=3 moves:", sus_t)
# draws by variant
for tag in sorted({g["tag"] for g in D}):
    t = [g for g in D if g["tag"] == tag]
    s = 0; tt = 0
    for g in t:
        gg = gm[(g["tag"], g["idx"])]
        if sum(1 for m in gg["moves"] if m["sage"] and m["before"] >= 150) >= 3: s += 1
        if sum(1 for m in gg["moves"] if (not m["sage"]) and m["before"] >= 150) >= 3: tt += 1
    print(tag, len(t), "sage had edge", s, "taha had edge", tt)
# final eval at game end for drawn games where Sage had edge: how far did eval fall? first fall
rows = [r for r in csv.DictReader(open("mistakes.csv")) if r["kind"] == "draw_blown_advantage"]
# per game first blown
first = {}
for r in rows:
    k = (r["tag"], r["idx"])
    if k not in first or int(r["ply"]) < int(first[k]["ply"]): first[k] = r
print("games with a blown advantage (d20, pre>=150, loss>=100)", len(first), collections.Counter(r["phase"] for r in first.values()), collections.Counter(r["type"] for r in first.values()).most_common())
# Sage losses where Sage was ahead (>=150) earlier: games lost after having edge
lost = [g for g in GS if g["sage_score"] == 0]
print("lost games where Sage had >=150 at some point:", sum(1 for g in lost if g["max_adv"] >= 150), ">=100:", sum(1 for g in lost if g["max_adv"] >= 100), "of", len(lost))
# wins: max taha adv
