import csv, chess, json, collections, random
RE = json.load(open("replay_eval.json"))
cl = lambda x: max(-1500, min(1500, x))
byk = collections.defaultdict(dict)
for r in RE:
    if r["mode"] in ("normal","long"): byk[(r["tag"], r["idx"])][r["mode"]] = r
R = [r for r in csv.DictReader(open("mistakes.csv")) if r["kind"] in ("decisive","biggest_drop_no_single_decisive")]
def show(r, note=""):
    b = chess.Board(r["fen"]); k = (r["tag"], int(r["idx"])); d = byk[k]
    bm = b.san(chess.Move.from_uci(r["sf_best"]))
    ln = d["normal"]["sage_move"]; ll = d["long"]["sage_move"]
    print(f'{r["tag"]} g{r["idx"]} ply{r["ply"]} {r["phase"]} {r["type"]} | Sage {r["move"]} (SF best {bm}) pre {r["pre_cp"]} post {r["post_cp"]} loss {r["loss"]} | replay0.25s={ln==r["uci"]} replay1s={"same" if ll==r["uci"] else "diff"} sagescore {d["normal"]["score"]}/{d["long"]["score"]} d{d["normal"]["depth"]}/{d["long"]["depth"]}')
    print("   ", r["fen"], "| SF pv after:", r["post_pv"], "| SF best pv:", r["pre_pv"], note)
random.seed(11)
def pick(f, n=4):
    c = [r for r in R if f(r)]
    for r in random.sample(c, min(n, len(c))): show(r)
print("== eval drift mg turning pt, loss>=150, Sage repeats at 1s")
pick(lambda r: r["type"]=="positional:eval_drift" and r["phase"]=="middlegame" and int(r["pre_cp"])>-60 and int(r["loss"])>=150 and byk[(r["tag"],int(r["idx"]))]["long"]["sage_move"]==r["uci"], 5)
print("== endgame defence drift few pieces")
pick(lambda r: r["type"]=="endgame_defence_drift" and int(r["pre_cp"])>-60 and int(r["loss"])>=150 and byk[(r["tag"],int(r["idx"]))]["long"]["sage_move"]==r["uci"], 5)
print("== hangs: quiet refutation, long fixes")
pick(lambda r: r["type"]=="tactical:hangs_material" and int(r["pre_cp"])>-60 and byk[(r["tag"],int(r["idx"]))]["long"]["sage_move"]!=r["uci"], 4)
print("== hangs: not fixed at 1s")
pick(lambda r: r["type"]=="tactical:hangs_material" and int(r["pre_cp"])>-60 and byk[(r["tag"],int(r["idx"]))]["long"]["sage_move"]==r["uci"], 4)
print("== opening")
pick(lambda r: r["phase"]=="opening" and int(r["pre_cp"])>-60, 6)
print("== king safety / passed pawn")
pick(lambda r: r["type"]=="king_safety" and int(r["pre_cp"])>-100, 3)
pick(lambda r: r["type"]=="passed_pawn" and int(r["pre_cp"])>-100, 3)
