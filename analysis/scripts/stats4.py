import json, collections, statistics as st
G = json.load(open("pass1.json"))
# blunder rate vs time-spent bucket (sage, taha), middlegame+endgame, |before|<=500
for side in (True, False):
    b = collections.defaultdict(lambda: [0, 0])
    for g in G:
        for m in g["moves"]:
            if m["sage"] != side or m["t"] is None or abs(m["before"]) > 500: continue
            tb = "<0.1" if m["t"] < .1 else "0.1-0.2" if m["t"] < .2 else "0.2-0.3" if m["t"] < .3 else "0.3-0.5" if m["t"] < .5 else ">=0.5"
            b[tb][0] += 1; b[tb][1] += (max(0, m["before"] - m["after"]) >= 100)
    print("sage" if side else "taha", {k: (v[0], round(100 * v[1] / v[0], 2)) for k, v in sorted(b.items())})
# time spent by clock remaining
for side in (True, False):
    b = collections.defaultdict(list)
    for g in G:
        for m in g["moves"]:
            if m["sage"] != side or m["t"] is None: continue
            cb = "<3" if m["clock"] < 3 else "3-5" if m["clock"] < 5 else "5-7" if m["clock"] < 7 else "7+"
            b[cb].append(m["t"])
    print("sage" if side else "taha", {k: (len(v), round(st.mean(v), 3)) for k, v in sorted(b.items())})
# total time used per game: avg final clock
fc = {True: [], False: []}
for g in G:
    for s in (True, False):
        ms = [m for m in g["moves"] if m["sage"] == s]
        if ms: fc[s].append(ms[-1]["clock"] - (ms[-1]["t"] or 0))
print("final clock (approx) sage", st.mean(fc[True]), "taha", st.mean(fc[False]))
# sage time on moves where |before|>=300 (clear position) vs close
for side in (True, False):
    b = collections.defaultdict(list)
    for g in G:
        for m in g["moves"]:
            if m["sage"] != side or m["t"] is None: continue
            k = "<=50" if abs(m["before"]) <= 50 else "50-150" if abs(m["before"]) <= 150 else "150-400" if abs(m["before"]) <= 400 else ">400"
            b[k].append(m["t"])
    print("sage" if side else "taha", {k: round(st.mean(v), 3) for k, v in b.items()})
# time spent on move AFTER a big eval drop in the previous own search? skip. Time on decisive vs same-phase average
