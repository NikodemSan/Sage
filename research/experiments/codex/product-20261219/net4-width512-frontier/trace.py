import os,sys,ctypes,shutil,random,json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent
P=R.parent/'net4-width512-regions11'
A=R/'engine'
A.mkdir(exist_ok=True)
for f in (P/'k8').iterdir():
    if f.suffix in ['.py','.npz']:shutil.copyfile(f,A/f.name)
assert hashlib.sha256((A/'weights.npz').read_bytes()).hexdigest()=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
s=(A/'zsearch.py').read_text(encoding='utf8')
def patch(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
patch('SI_SIZE = 12','SI_SIZE = 256 + 200000 * 40')
patch('    if depth <= 0:\n        return qsearch(','''    if depth <= 0:
        sinfo[16] = sinfo[SI_NODES]+1
        return qsearch(''')
patch('            make_null(bd, st, undo, hs)','            sinfo[128+ply] = 0\n            make_null(bd, st, undo, hs)')
patch('    # transposition table\n    key = hs[hl + ply]','    trace_parent = sinfo[SI_NODES]\n    # transposition table\n    key = hs[hl + ply]')
patch('        ss[row, SS_PT] = pt','''        ss[row, SS_PT] = pt
        sinfo[128+ply] = m
        if ply < 32:
            sinfo[32+ply] = trace_parent''')
a='        stand = corrected(corr, side, pawn_key(bd), raw)'
patch(a,a+'''
        if 0 < ply <= 32 and not tt_hit and sinfo[16] == sinfo[SI_NODES]:
            eligible = True
            for ti in range(ply):
                if sinfo[128+ti] == 0:
                    eligible = False
                    break
            if eligible:
                tn = gen_moves(bd, st, mv, True)
                for ti in range(tn):
                    tm = mv[ti]
                    if (tm & M_PROMO) or not (tm & F_CAPTURE) or see_ge(bd, tm, 0, sbuf):
                        eligible = False
                        break
            if eligible:
                off = 256 + sinfo[12]*40
                sinfo[12] += 1
                if off+40 <= len(sinfo):
                    sinfo[off] = sinfo[32+ply-1]
                    sinfo[off+1] = ply
                    sinfo[off+2] = key
                    sinfo[off+3] = sinfo[SI_NODES]
                    sinfo[off+4] = raw
                    sinfo[off+5] = stand
                    sinfo[off+6] = alpha
                    sinfo[off+7] = beta
                    for ti in range(ply):
                        sinfo[off+8+ti] = sinfo[128+ti]''')
(A/'zsearch.py').write_text(s,encoding='utf8')
assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<2)
os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
sys.path.insert(0,str(A))
import numpy as np,chess,numba,zengine as eng,zboard as zb
roots=json.loads((P/'roots.json').read_bytes())
refs=[json.loads(x)['result'] for x in (P/'counter8-verified.jsonl').read_text().splitlines()[1:]]
assert len(roots)==len(refs)==48
out=[]
used=set()
for i,(root,ref) in enumerate(zip(roots,refs)):
    e=eng.Engine(str(A/'weights.npz'))
    e.tt.fill(0)
    b=chess.Board()
    for u in root['moves']:
        e.set_position(b.fen())
        b.push_uci(u)
    assert root['fen']==b.fen()==ref['fen']
    ret=e.search(root['fen'],1000000,1000000,max_depth=15,allow_rescue=False)
    it=[{a:b for a,b in row.items() if a!='ms'} for row in e.last_info['iterations']]
    assert it==ref['it'] and list(ret)==ref['ret'] and e.last_info['stats']['nodes']==ref['nodes'],(i,ret,ref['ret'])
    n=int(e.sinfo[12])
    assert 0<=n<=200000
    rows=e.sinfo[256:].reshape(-1,40)[:n]
    groups={}
    for r in rows:
        groups.setdefault(int(r[0]),{}).setdefault(int(r[2]),r)
    pool=[list(g.values()) for g in groups.values() if len(g)>1]
    rng=random.Random(171226+i)
    rng.shuffle(pool)
    pairs=[]
    for g in pool:
        x,y=rng.sample(g,2)
        children=[]
        for v in (x,y):
            parent,ply,key,node,raw,stand,alpha,beta=v[:8].tolist()
            p=b.copy(stack=False)
            path=[zb.move_to_uci(int(m)) for m in v[8:8+ply]]
            for m in path:p.push_uci(m)
            assert p.is_valid() and not p.is_check()
            fen=p.fen()
            p.pop()
            pf=p.fen()
            children.append(dict(uci=path[-1],fen=fen,node=node,raw=raw,stand=stand,alpha=alpha,beta=beta))
            if v is x:base=pf
            assert base==pf
        keys=[' '.join(f.split()[:4]) for f in [pf]+[c['fen'] for c in children]]
        if used.intersection(keys):continue
        used.update(keys)
        pairs.append(dict(parent=parent,path=path[:-1],fen=pf,children=children))
        if len(pairs)==16:break
    out.append(dict(i=i,root=root,nodes=ref['nodes'],ret=ref['ret'],it=it,eligible=n,parents=len(pool),pairs=pairs))
    print(i,n,len(pool),len(pairs),flush=True)
    del e,groups,rows,pool
(R/'trace.json').write_text(json.dumps(out,indent=1))
