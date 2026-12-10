import json, csv, random, collections
random.seed(7)
G = json.load(open("pass1.json"))
R = [r for r in csv.DictReader(open("mistakes.csv")) if r["kind"] in ("decisive","biggest_drop_no_single_decisive")]
dec = {(r["tag"], int(r["idx"])): int(r["ply"]) for r in R}
jobs = collections.defaultdict(list)
for g in G:
    key = (g["tag"], g["idx"])
    pos = []
    for m in g["moves"]:
        if not m["sage"]: continue
        clock = int(m["clock"] * 1000)
        if key in dec and m["ply"] == dec[key]:
            pos.append([m["i"], m["fen"], clock, m["move"], "normal"]); pos.append([m["i"], m["fen"], 40000, m["move"], "long"])
    jobs[g["tag"]].append(dict(tag=g["tag"], idx=g["idx"], positions=pos))
# random sample of 120 games, all sage moves (normal mode) for eval-bias study
samp = random.sample(G, 120)
sk = {(g["tag"], g["idx"]) for g in samp}
for g in samp:
    pos = [[m["i"], m["fen"], int(m["clock"]*1000), m["move"], "sample"] for m in g["moves"] if m["sage"] and m["ply"] > 0]
    jobs[g["tag"]].append(dict(tag=g["tag"], idx=g["idx"]+100000, positions=pos))
for tag, js in jobs.items():
    js = [j for j in js if j["positions"]]
    random.shuffle(js)
    for k in range(6):
        json.dump(js[k::6], open(f"jobs_{tag}_{k}.json", "w"))
    print(tag, len(js), sum(len(j["positions"]) for j in js))
