#!/usr/bin/env python3
"""Replay Sage (a given variant dir) on the positions where it was to move in recorded games, with the recorded clock,
to log its own search score/depth/move. usage: replay.py VARIANT_DIR JOBS.json OUT.json
JOBS: [{"tag","idx","positions":[[i,fen,clock_ms,played_uci],...]}]"""
import os, sys, json, time, tempfile, shutil, atexit
ROOT = os.path.abspath(sys.argv[1])
_cd = tempfile.mkdtemp(prefix="sage_numba_"); os.environ["NUMBA_CACHE_DIR"] = _cd
atexit.register(shutil.rmtree, _cd, True)
sys.path.insert(0, ROOT); os.chdir(ROOT)
import io
_o = sys.stdout; sys.stdout = sys.stderr
import agent
sys.stdout = _o
import zengine
_orig = zengine.budget
zengine.budget = lambda tl, inc=500, ply=0: _orig(tl, 100, ply)   # real increment is 100 ms
jobs = json.load(open(sys.argv[2]))
out = []
for j in jobs:
    for (i, fen, clock_ms, played, mode) in j["positions"]:
        agent.ENGINE.new_game()
        t0 = time.perf_counter()
        mv = agent.get_move(fen, int(clock_ms))
        li = agent.ENGINE.last_info
        out.append(dict(tag=j["tag"], idx=j["idx"], i=i, mode=mode, fen=fen, played=played, sage_move=mv, depth=li.get("depth"),
                        score=li.get("score_cp"), nodes=(li.get("stats") or {}).get("nodes"), ms=round((time.perf_counter() - t0) * 1000, 1)))
    json.dump(out, open(sys.argv[3], "w"))
json.dump(out, open(sys.argv[3], "w"))
