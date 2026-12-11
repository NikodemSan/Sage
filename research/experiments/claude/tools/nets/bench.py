import os,sys,time,tempfile
os.environ["NUMBA_CACHE_DIR"]=tempfile.mkdtemp()
D="<home>/Sage/sage_refined"; sys.path.insert(0,D); os.chdir(D)
t=time.time()
import agent, zsearch as zs
print("init",round(time.time()-t,1),"s", {k:zs.PARAMS[k] for k in ("RFP_MARGIN","LMR_BASE","ASP_WINDOW","FUT_BASE")}, flush=True)
E=agent.ENGINE
fens=["r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
"8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"]
tot=0
for f in fens:
    E.new_game(); E.search(f,1e9,1e9,max_depth=9); n=int(E.sinfo[zs.SI_NODES]); tot+=n
print("nodes",tot)
