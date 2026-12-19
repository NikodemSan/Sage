"""Build a private, bit-identical timing control and exact pawn cache on a copy."""
import json,hashlib,shutil,os
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
R=Path(__file__).resolve().parent
S=R.parent/'net4-width512-fast'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
source=json.loads((S/'sha256.json').read_bytes())
pins={}
def orig(rel):
    p=S/rel
    assert sha(p)==source[rel],rel
    pins[rel]=sha(p)
    return p
def write(rel,x):
    p=R/rel
    if rel.endswith('.py'):compile(x,rel,'exec')
    with p.open('x',encoding='utf8',newline='\n') as f:f.write(x)
def edit(x,t,r,n=1):
    assert x.count(t)==n,(t,x.count(t))
    return x.replace(t,r)
def board(x):
    x=edit(x,'ST_PAWN_KEY = 8','ST_PAWNS = 13  # Two 32-bit union occupancy words for pawns only.\nST_PAWN_KEY = 8')
    x=edit(x,'undo  int32[MAX_PLY, 4]','undo  int32[MAX_PLY+2, 11]')
    x=edit(x,'(MAX_PLY + 2, 9)','(MAX_PLY + 2, 11)')
    x=edit(x,'st[ST_OCCUPANCY:ST_OCCUPANCY + 4] = 0','st[ST_OCCUPANCY:ST_OCCUPANCY + 6] = 0')
    x=edit(x,'                    pawn_key ^= int(Z_PIECE[p, square]) & PAWN_KEY_MASK',
             '                    st[ST_PAWNS + OCC_WORD[square]] |= OCC_BIT[square]\n                    pawn_key ^= int(Z_PIECE[p, square]) & PAWN_KEY_MASK')
    for line in ('st[ST_OCCUPANCY + word] = undo[ply, 5 + word]','undo[ply, 5 + word] = st[ST_OCCUPANCY + word]'):
        x=edit(x,'for word in range(4):\n        '+line,'for word in range(6):\n        '+line)
    for target,sq,indent in [('pawn_key ^= captured_key & PAWN_KEY_MASK','csq',8),
                             ('pawn_key ^= captured_key & PAWN_KEY_MASK','to',12),
                             ('pawn_key ^= from_key & PAWN_KEY_MASK','fr',8),
                             ('pawn_key ^= Z_PIECE[p, to] & PAWN_KEY_MASK','to',12)]:
        marker='\n'+' '*indent+target
        x=edit(x,marker,marker+'\n'+' '*indent+f'st[ST_PAWNS + OCC_WORD[{sq}]] ^= OCC_BIT[{sq}]')
    return x
def evaluator(x):
    idx=x.index('@fixed(',x.index('    return np.int64(t)\n'))
    x=x[:idx]+(R/'pairs_eval.py.inc').read_text()+'\n'+x[idx:]
    line=next(t for t in x.splitlines() if t.startswith('    total=np.int64(w2[offset+2*h])'))
    return edit(x,line,'''    if w1.shape[0]==PBASE+PCOUNT+1 and h==512:
        slot=pair_slot(bd,st,acc,w1)
        row=CACHE_BEGIN+(slot>>1)
        total=np.int64(w2[offset+2*h])*QA*QA+pair_dot(acc[ply,side],acc[ply,side^1],
              acc[row,side],acc[row,side^1],(slot&1)*PWIDTH,w2[offset:offset+h],w2[offset+h:offset+2*h])
    else:
    '''+line)
def driver(x):
    prefix,suffix=x.split('    def load_nnue(')
    return prefix+'    def load_nnue('+edit(suffix,
        '        self.acc = np.zeros((zb.MAX_PLY + 2, 2,', '''        if self.w1.shape!=(ze.PBASE+ze.PCOUNT+1,512) or self.w2.shape!=(8200,):
            raise ValueError("Expected the pair-augmented 512 network")
        self.acc = np.zeros((ze.CACHE_BEGIN + ze.CACHE_SIZE//2, 2,''')
def worker(x):
    x=x.replace("'k8/weights.npz'","'base/weights.npz'")
    x=edit(x,"e.w1.shape==(k*768+1,512)","e.w1.shape==(k*768+1+1488*int(arm=='pairs'),512)")
    x=edit(x,"        if arm!='fast':return","        pawns=[0,0]")
    x=edit(x,"                if p==1 or p==7:pkey^=int(zb.Z_PIECE[p,j])","""                if p==1 or p==7:
                    pkey^=int(zb.Z_PIECE[p,j])
                    pawns[i//32]|=1<<(i%32)
        if arm=='pairs':assert pawns==[int(x)&0xffffffff for x in st[zb.ST_PAWNS:zb.ST_PAWNS+2]]""")
    x=edit(x,"    return dict(digest=digest.hexdigest(),checks=checks)","""    if arm=='pairs':
        assert not np.any(e.w1[6144:-1])
        if sys.argv[2]=='2':
            import oracle
            counts=oracle.check(zb,ze,e,fenlist)
            with (R/'oracle.json').open('x') as f:json.dump(counts,f,indent=1)
    return dict(digest=digest.hexdigest(),checks=checks)""")
    return x
def harness(x):
    x=edit(x,"'fast' if worker%2 else 'k8'","'pairs' if worker%2 else 'base'")
    return edit(x,"'worker.py','run.py'","'worker.py','oracle.py','pairs_eval.py.inc','run.py'")
def report(x):
    x=edit(x,"d['arm']=='fast'","d['arm']=='pairs'")
    x=edit(x,"print(report)","""report['oracle']=json.loads((R/'oracle.json').read_bytes())
assert report['oracle']['queries']==23859+2*841
report['pairs']=report.pop('fast')
report['meetsCostGate']=bool(report['speedPercent']>=-10)
print(report)""")
    return edit(x,"'.py','.json'","'.py','.inc','.json'")
def build():
    for name in ('base','pairs'):(R/name).mkdir()
    for name in ('agent.py','sl_spec.py','zeval.py','zsearch.py','zboard.py','zengine.py','weights.npz'):
        s=orig('fast/'+name)
        shutil.copyfile(s,R/'base'/name)
        if name=='weights.npz':
            with np.load(s) as z:d={k:z[k] for k in z.files}
            w=d['w1']
            assert w.shape==(6145,512)
            d['w1']=np.vstack([w[:-1],np.zeros((1488,512),np.int16),w[-1:]])
            np.savez(R/'pairs'/name,**d)
        elif name in ('zsearch.py','agent.py','sl_spec.py'):
            shutil.copyfile(s,R/'pairs'/name)
        else:
            f={'zeval.py':evaluator,'zboard.py':board,'zengine.py':driver}[name]
            write('pairs/'+name,f(s.read_text(encoding='utf8')))
    for name in ('test.json','roots.json','pin.jsonl','counter8-verified.jsonl'):
        shutil.copyfile(orig(name),R/name)
    for f in (worker,harness,report):
        name=('run' if f==harness else f.__name__)+'.py'
        write(name,f(orig(name).read_text(encoding='utf8')))
    data={p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.is_file() and p.suffix in ('.md','.json','.jsonl','.npz','.py','.inc')}
    write('inputs.json',json.dumps(dict(parent=S.name,source=pins,hashes=data),sort_keys=True,indent=1))
if __name__=='__main__':build()
