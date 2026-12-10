#!/usr/bin/env python3
"""Replay taha_v9 on sampled positions (same positions/clock as Sage sample) to get its own score. usage: replay_taha.py JOBS OUT"""
import os, sys, json, time, tempfile, shutil, atexit
ROOT = os.path.expanduser("~/sage/opponents/taha_v9")
_cd = tempfile.mkdtemp(prefix="taha_numba_"); os.environ["NUMBA_CACHE_DIR"] = _cd
atexit.register(shutil.rmtree, _cd, True)
jobs = json.load(open(sys.argv[1])); outp = sys.argv[2]
sys.path.insert(0, ROOT); os.chdir(ROOT)
_o = sys.stdout; sys.stdout = sys.stderr
import agent
sys.stdout = _o
agent._increment_ms = 100
out = []
for j in jobs:
    for (i, fen, clock_ms, played, mode) in j["positions"]:
        if mode != "sample": continue
        search_reset = getattr(agent.search_engine, "reset_game_tables", None)
        if search_reset: search_reset(agent._search_context)
        agent._observed_board = None
        mv = agent.get_move(fen, int(clock_ms))
        d = agent.last_diagnostics
        out.append(dict(tag=j["tag"], idx=j["idx"], i=i, mode="taha_sample", fen=fen, played=played, sage_move=mv, depth=d.get("depth"), score=d.get("score"), nodes=d.get("nodes"), ms=d.get("ms")))
    json.dump(out, open(outp, "w"))
json.dump(out, open(outp, "w"))
