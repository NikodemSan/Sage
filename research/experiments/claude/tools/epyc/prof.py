import os,sys,time,tempfile
os.environ.setdefault("NUMBA_CACHE_DIR",tempfile.mkdtemp())
d=os.path.abspath(sys.argv[1]); sys.path.insert(0,d); os.chdir(d)
import agent, zsearch as zs
E=agent.ENGINE
F=["r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP1B1PPP/R2QKB1R w KQ - 0 8",
"r2q1rk1/1b1nbppp/p2ppn2/1p6/3NP3/1BN1BP2/PPPQ2PP/2KR3R w - - 0 11",
"r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
"3r2k1/pp3ppp/2n1b3/2p5/2P5/1P2BN2/P4PPP/3R2K1 w - - 0 22"]
sys.path.insert(0,"<vm-home>/sage/epyc"); import perfmap, zboard, zeval; perfmap.write_perf_map([zboard,zeval,zs])
print("START",os.getpid(),flush=True); time.sleep(2)
n=0
for f in F:
    E.new_game(); E.search(f,1e12,float(sys.argv[2])); n+=int(E.sinfo[0])
print("nodes",n,flush=True); time.sleep(float(os.environ.get("HOLD","0")))
