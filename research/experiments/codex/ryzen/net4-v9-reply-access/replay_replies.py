"""Capped Net 4 replays with one reply promoted at one exact child board."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess
import sys

from scout import ARCHIVES, CPUS, ROOT, STOCKFISH, chess, games, oracle_search, pin, read, sha, write

AUDIT = ROOT.parent/"net4-defence-replay"
sys.path.insert(1,str(AUDIT))
import replay as previous

WATCH = (
    "KEY", "MOVE", "PROMOTE", "MAIN", "QS", "TT", "LIST", "PICKED", "SEARCHED", "REDUCED",
    "FULL", "DEPTH", "ALPHA", "BETA", "RESULT",
)
PERSISTENT = ("tt","history","cont","caphist","counter","corr","sinfo")


def prepare(package, archive):
    previous.ROOT = ROOT
    previous.MATCH = ARCHIVES[archive]
    manifest = previous.prepare(package)
    source = ROOT/"engines"/package/"zsearch.py"
    text = source.read_text(encoding="utf-8")
    subst = previous.subst
    text = subst(text,"SI_SIZE = 14",
                 ", ".join("SI_W_"+k for k in WATCH)+f" = range(14, {14+len(WATCH)})\nSI_SIZE = {14+len(WATCH)}")
    text = subst(text,"    # transposition table\n    key = hs[hl + ply]",
                 "    # transposition table\n    key = hs[hl + ply]\n"
                 "    watched = ply == 1 and excluded == 0 and sinfo[SI_W_MOVE] != 0 and key == np.uint64(sinfo[SI_W_KEY])\n"
                 "    if watched:\n        sinfo[SI_W_MAIN] += 1")
    text = subst(text,
                 "        if not pv_node and tt_depth >= depth:\n"
                 "            if tt_flag == TT_EXACT or (tt_flag == TT_LOWER and tt_score >= beta) or (tt_flag == TT_UPPER and tt_score <= alpha):\n                return tt_score",
                 "        if not pv_node and tt_depth >= depth:\n"
                 "            if tt_flag == TT_EXACT or (tt_flag == TT_LOWER and tt_score >= beta) or (tt_flag == TT_UPPER and tt_score <= alpha):\n"
                 "                if watched:\n                    sinfo[SI_W_TT] += 1\n                return tt_score")
    text = subst(text,"    n = gen_moves(bd, st, mv, False)\n    score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move)",
                 "    n = gen_moves(bd, st, mv, False)\n    score_moves(bd, mv, sc, n, tt_move, killers, history, cont, caphist, ply, prev_pt, prev2_pt, counter_move)\n"
                 "    if watched:\n"
                 "        sinfo[SI_W_LIST] += 1\n"
                 "        if sinfo[SI_W_PROMOTE]:\n"
                 "            for wi in range(n):\n"
                 "                if mv[wi] == sinfo[SI_W_MOVE]:\n"
                 "                    sc[wi] = SC_TT + 1\n"
                 "                    break")
    text = subst(text,"        if m == excluded or (is_root", "        watch_move = watched and m == sinfo[SI_W_MOVE]\n"
                 "        if watch_move:\n            sinfo[SI_W_PICKED] += 1\n"
                 "        if m == excluded or (is_root")
    text = subst(text,"        score = 0\n        while True:\n            c_depth = new_depth",
                 "        if watch_move:\n"
                 "            sinfo[SI_W_SEARCHED] += 1\n"
                 "            sinfo[SI_W_DEPTH] = depth\n"
                 "            sinfo[SI_W_ALPHA] = alpha\n"
                 "            sinfo[SI_W_BETA] = beta\n"
                 "        score = 0\n        while True:\n            c_depth = new_depth")
    text = subst(text,"            score = -negamax(bd, st, undo, hs, mvbuf, scbuf, c_depth, c_alpha, c_beta, sinfo, tinfo,",
                 "            if watch_move:\n"
                 "                if stage == 0:\n                    sinfo[SI_W_REDUCED] += 1\n"
                 "                else:\n                    sinfo[SI_W_FULL] += 1\n"
                 "            score = -negamax(bd, st, undo, hs, mvbuf, scbuf, c_depth, c_alpha, c_beta, sinfo, tinfo,")
    text = subst(text,"            if sinfo[SI_STOP] or score <= alpha:\n                break",
                 "            if watch_move:\n                sinfo[SI_W_RESULT] = score\n"
                 "            if sinfo[SI_STOP] or score <= alpha:\n                break")
    text = subst(text,"    if depth <= 0:\n        return qsearch(",
                 "    if depth <= 0:\n"
                 "        if ply == 1 and sinfo[SI_W_MOVE] and hs[hl + ply] == np.uint64(sinfo[SI_W_KEY]):\n"
                 "            sinfo[SI_W_QS] += 1\n"
                 "        return qsearch(")
    source.write_text(text,encoding="utf-8",newline="\n")
    path = ROOT/"engines"/package/"zengine.py"
    text = path.read_text(encoding="utf-8")
    text = subst(text,'forced: str = "")','forced: str = "", watch=(0, 0, 0))')
    text = subst(text,'        self.sinfo[zs.SI_NODE_CAP] = node_cap',
                 '        self.sinfo[zs.SI_NODE_CAP] = node_cap\n'
                 '        self.sinfo[zs.SI_W_KEY], self.sinfo[zs.SI_W_MOVE], self.sinfo[zs.SI_W_PROMOTE] = watch')
    path.write_text(text,encoding="utf-8",newline="\n")
    manifest["diagnostics"].update({f:sha(ROOT/"engines"/package/f) for f in ("zengine.py","zsearch.py")})
    return manifest


def freeze():
    cases = read(ROOT/"cases.json")["cases"]
    archives = {"pin":"fresh","faster":"fresh","pawn-key":"earlier"}
    builds = {case["arm"] for case in cases}
    packages = {build:prepare(build, archives[build]) for build in sorted(builds)}
    early = read(ARCHIVES["earlier"]/"plan.json")
    late = read(ARCHIVES["fresh"]/"plan.json")
    assert all(early["files"]["pin"][file]==late["files"]["pin"][file] for file in previous.FILES)
    schedule = [[] for _ in CPUS]
    for index in range(len(cases)):
        schedule[index%len(CPUS)].append(index)
    write(ROOT/"replay-plan.json",dict(scout=sha(ROOT/"cases.json"),harness=sha(Path(__file__)),
          packages=packages,cpus=CPUS,schedule=schedule,depths=[20,22],oracle=sha(STOCKFISH),
          archive_state="API-visible history from original first Sage call; reconstruct previous two own searches at recorded depth and nodes.",
          arm="Only promote agreed Stockfish reply to first in an otherwise existing negamax list, at ply 1 on exact Zobrist board after logged move.",
          tc="Archive node cap; logged completed depth or one later for a partial iteration. Extra iteration starts from same warmed snapshot at <= 1.60 times logged nodes.",
          standalone="For diagnosis only, after logged move, compare normal and restricted reply at equal caps of half archived root work and matched depth cap.",
          scoring="Call an improvement or regression at 30 cp in the same direction at D20 and D22."))


def play_case(package, idx, case, game, sf, plan):
    import agent
    import zboard as zb
    import zsearch as zs

    engine=agent.ENGINE
    def code(b, move):
        bd=engine.bd.copy()
        st=engine.st.copy()
        zb.set_fen(bd,st,b.fen())
        buffer=engine.mvbuf[0].copy()
        count=zb.gen_moves(bd,st,buffer,False)
        encoded,=(int(m) for m in buffer[:count] if zb.move_to_uci(m)==move)
        key=int(zb.compute_hash(bd,st))
        if key>=2**63:
            key-=2**64
        return key,encoded

    def search(board,cap,depth,forced="",watch=(0,0,0)):
        move,score,reached=engine.search(board.fen(),60000,90000,max_depth=depth,allow_rescue=False,
                                         node_cap=cap,forced=forced,watch=watch)
        assert chess.Move.from_uci(move) in board.legal_moves and engine.last_info["stats"]["nodes"]<=cap
        return dict(move=move,score=score,depth=reached,info=engine.last_info,
                    watch={k.lower():int(engine.sinfo[getattr(zs,"SI_W_"+k)]) for k in WATCH[3:]},
                    pv=zs.find_pv(engine.bd,engine.st,engine.undo,engine.hs,engine.tt,max_len=14))

    engine.new_game()
    engine.sinfo[:]=0
    board=chess.Board(game["fen"])
    before=game["moves"][:len(case["prefix"])]
    recent={row["ply"] for row in [r for r in before if r["engine"]==package][-2:]}
    prime=[]
    for row,move in zip(before,case["prefix"],strict=True):
        assert row["response"]["move"]==move and row["request"]["fen"]==board.fen()
        history=row["response"]
        if row["engine"]==package:
            engine.set_position(board.fen())
            if row["ply"] in recent and history["nodes"] and history["depth"]:
                warm=search(board,history["nodes"]+1,history["depth"])
                prime.append(dict(ply=row["ply"],original=history,replay=warm))
            engine.push_own_move(code(board,move)[1])
        board.push_uci(move)
    assert board.fen()==case["fen"]
    frozen={k:getattr(engine,k).copy() for k in PERSISTENT}
    game_hashes=list(engine.game_hashes)

    def reset():
        engine.game_hashes=list(game_hashes)
        for name,array in frozen.items():
            getattr(engine,name)[:]=array

    hist=case["logged"]["response"]
    board_reply=board.copy(stack=True)
    board_reply.push_uci(hist["move"])
    oracle_replies=[case["grades"][str(d)]["played"]["pv"][1:2] for d in plan["depths"]]
    reply=oracle_replies[0][0] if oracle_replies[0] and oracle_replies[0]==oracle_replies[1] else None
    watch=(*code(board_reply,reply),0) if reply else (0,0,0)
    cap=hist["nodes"]
    depth=hist["depth"]
    reset()
    ordinary=search(board,cap+1,depth,watch=watch)
    def exact(result):
        return (result["move"],result["score"],result["info"]["stats"]["nodes"]) == (hist["move"],hist["score_cp"],cap)
    partial=False
    if not exact(ordinary) and ordinary["info"]["stats"]["nodes"]<=cap:
        reset()
        with_partial=search(board,cap,depth+1,watch=watch)
        if exact(with_partial):
            ordinary=with_partial
            partial=True
    analyses={}
    if reply:
        reset()
        analyses["priority"]=search(board,cap,depth+int(partial),watch=(*watch[:2],1))
        if not case["control"]:
            for name,forced in (("defender", ""),("forced_defence",reply)):
                reset()
                engine.set_position(board.fen())
                engine.push_own_move(code(board,hist["move"])[1])
                analyses[name]=search(board_reply,max(1000,cap//2),max(1,depth-1),forced=forced)
    reset()
    analyses["extra"]=search(board,int(cap*1.60),depth+1,watch=watch)
    graded={}
    moves={ordinary["move"],hist["move"],*(analyses[k]["move"] for k in ("priority","extra") if k in analyses)}
    for d in plan["depths"]:
        existing={x["move"]:x for x in case["grades"][str(d)].values()}
        graded[d]={move:existing.get(move) or oracle_search(sf,board,chess.engine.Limit(depth=d),
                                                              chess.Move.from_uci(move)) for move in sorted(moves)}
    return dict(id=idx,case=case,reply=reply,prime=prime,ordinary=ordinary,archive_exact=exact(ordinary),
                partial=partial, analyses=analyses,grade=graded)


def worker(lane,build):
    p=read(ROOT/"replay-plan.json")
    assert p["scout"]==sha(ROOT/"cases.json") and p["harness"]==sha(Path(__file__)) and p["oracle"]==sha(STOCKFISH)
    pin(CPUS[lane])
    cases=read(ROOT/"cases.json")["cases"]
    all_games={a:games(a) for a in ARCHIVES}
    package=ROOT/"engines"/build
    assert all(sha(package/file)==digest for file,digest in p["packages"][build]["diagnostics"].items())
    for key in tuple(os.environ):
        if key.upper().startswith("SAGE_"):
            del os.environ[key]
    os.environ["NUMBA_CACHE_DIR"]=str(package/f"numba-cache-{lane}")
    helper_paths = (AUDIT, ROOT.parent/"net4-v9-search-loss-audit")
    sys.path[:] = [str(package), *(entry for entry in sys.path if Path(entry).resolve() not in helper_paths)]
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
        sf.configure({"Threads":1,"Hash":64})
        rows=[]
        for i in p["schedule"][lane]:
            c=cases[i]
            if c["arm"]!=build:
                continue
            row=play_case(build,i,c,all_games[c["archive"]][c["round"]],sf,p)
            rows.append(row)
            write(ROOT/"raw"/f"case-{i}.json",dict(plan=sha(ROOT/"replay-plan.json"),lane=lane,row=row))
            print(i,c["archive"],c["opening"],c["round"],c["control"],row["archive_exact"],
                  row["reply"],row["ordinary"]["move"],{k:v["move"] for k,v in row["analyses"].items()},flush=True)


def run():
    p=read(ROOT/"replay-plan.json")
    cases=read(ROOT/"cases.json")["cases"]
    def launch(lane):
        for build in sorted({cases[i]["arm"] for i in p["schedule"][lane]}):
            with (ROOT/"raw"/f"replay-{lane}-{build}.log").open("xb") as log:
                subprocess.run([sys.executable,"-B",str(Path(__file__)),"worker",str(lane),build],cwd=ROOT,stdout=log,
                               stderr=log,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    with ThreadPoolExecutor(max_workers=len(CPUS)) as pool:
        list(pool.map(launch,range(len(CPUS))))
    results=[read(ROOT/"raw"/f"case-{i}.json") for i in range(len(cases))]
    assert all(r["plan"]==sha(ROOT/"replay-plan.json") for r in results)
    write(ROOT/"replays.json",dict(plan=sha(ROOT/"replay-plan.json"),results=results))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["freeze","run","worker"])
    p.add_argument("lane",type=int,nargs="?")
    p.add_argument("build",nargs="?")
    args=p.parse_args()
    if args.mode=="worker":
        worker(args.lane,args.build)
    elif args.mode=="freeze":
        freeze()
    else:
        run()
