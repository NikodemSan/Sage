import sys, random
from common import *
from randpos import rand_pos
E, zengine, zs, zb, ze = load(None)
rng=random.Random(int(sys.argv[1])); N=int(sys.argv[2]); D=int(sys.argv[3]) if len(sys.argv)>3 else 10
sets=[('Q','R'),('Q','N','P'),('R','B','P','P'),('Q',),('R','N')]
bsets=[('R','N','P'),('Q','P'),('R','B'),('N','P','P'),('Q','R')]
flag=0; mates=0
for g in range(N):
    b=rand_pos(rng, rng.choice(sets), rng.choice(bsets))
    fen=b.fen()
    E.new_game(); E.pondering=True
    E.search(fen,1e9,1e9,max_depth=D,allow_rescue=False)
    E.pondering=False
    its=E.last_info['iterations']
    sc=[it['score_cp'] for it in its]; mv=[it['move'] for it in its]
    first=next((i for i,s in enumerate(sc) if i+1>=4 and abs(s)>zs.MATE_BOUND),None)
    if first is None: continue
    mates+=1; s0=sc[first]
    bad=any((s0>0 and s<=zs.MATE_BOUND) or (s0<0 and s>=-zs.MATE_BOUND) for s in sc[first+1:])
    worse_loss = s0<0 and min(sc[first:])<s0   # side getting mated: later depth finds a *longer* defence? (score higher is longer)
    longer_def = s0<0 and max(sc[first:])>s0
    shorter = s0>0 and max(sc[first:])>s0
    if bad or shorter or longer_def:
        flag+=1
        tag='REFUTED' if bad else ('SHORTERMATE' if shorter else 'LONGERDEFENCE')
        print(tag, fen, 'd'+str(first+1), 'scores', sc[first:], 'moves', mv[first:], flush=True)
print(f'positions={N} mate_at_d>=4={mates} flagged={flag}')
