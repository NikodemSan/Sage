"""Depth at which a mate score is first found: base vs variant that exempts quiet checks from LMP/futility."""
import sys, random, subprocess, json
from common import *
from randpos import rand_pos
E, zengine, zs, zb, ze = load(sys.argv[1])
rng=random.Random(int(sys.argv[2])); N=int(sys.argv[3]); D=9
sets=[('Q','R','B'),('Q','N','P'),('R','B','P','P'),('Q','R'),('R','N','B')]
bsets=[('R','N','P','P','P'),('Q','P','P'),('R','B','P'),('N','P','P'),('Q','R','P')]
out=[]
tot_nodes=0
for g in range(N):
    b=rand_pos(rng, rng.choice(sets), rng.choice(bsets))
    E.new_game(); E.pondering=True
    E.search(b.fen(),1e9,1e9,max_depth=D,allow_rescue=False); E.pondering=False
    its=E.last_info['iterations']; tot_nodes+=its[-1]['nodes']
    first=next((it['depth'] for it in its if it['score_cp']>zs.MATE_BOUND),None)
    out.append(first)
print(json.dumps({'first_mate_depth':out,'nodes':tot_nodes}))
