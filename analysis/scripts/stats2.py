import json, collections, statistics as st
G = json.load(open("pass1.json"))
def cap(x): return max(-300, min(300, x))
acc = collections.defaultdict(lambda: collections.defaultdict(list))
for g in G:
    for m in g["moves"]:
        side = "sage" if m["sage"] else "taha"
        # only count positions not already decided (|before|<=500)
        if abs(m["before"]) > 500: continue
        l = max(0, min(m["before"], 500) - max(m["after"], -500))
        acc[side][m["phase"]].append(l); acc[side]["all"].append(l)
for side in acc:
    for ph, v in acc[side].items():
        n = len(v); print(side, ph, n, "ACPL", round(st.mean(v), 1), "blunders>=100 per 100 mv", round(100*sum(1 for x in v if x >= 100)/n, 2), ">=200", round(100*sum(1 for x in v if x >= 200)/n, 2), ">=50", round(100*sum(1 for x in v if x >= 50)/n, 2))
# by variant
for tag in sorted({g["tag"] for g in G}):
    for side in ("sage", "taha"):
        v = [max(0, min(m["before"], 500) - max(m["after"], -500)) for g in G if g["tag"] == tag for m in g["moves"] if (m["sage"] == (side == "sage")) and abs(m["before"]) <= 500]
        print(tag, side, len(v), round(st.mean(v), 1), round(100*sum(1 for x in v if x >= 100)/len(v), 2))
# ACPL by ply bucket
for side in ("sage", "taha"):
    out = []
    for b in range(0, 10):
        v = [max(0, min(m["before"], 500) - max(m["after"], -500)) for g in G for m in g["moves"] if (m["sage"] == (side == "sage")) and abs(m["before"]) <= 500 and m["ply"] // 20 == b]
        out.append((b * 20, len(v), round(st.mean(v), 1) if v else None))
    print(side, out)
# opening pairs
pairs = collections.defaultdict(list)
for g in G: pairs[(g["tag"], g["start_fen"])].append(g["sage_score"])
c = collections.Counter()
for k, v in pairs.items():
    if len(v) == 2: c[tuple(sorted(v))] += 1
print(c)
