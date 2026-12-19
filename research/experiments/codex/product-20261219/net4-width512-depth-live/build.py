"""Generate local variants of T13, leaving all inputs untouched."""
from pathlib import Path
import hashlib,json,shutil
R=Path(__file__).resolve().parent
A=R.parent/'net4-width512-depth-rows'
F=R.parent/'net4-width512-fast'
Z=F/'fast'
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,v):
    with p.open('x',encoding='utf8',newline='\n') as f:json.dump(v,f,indent=1,sort_keys=True)
def one(s,x,y):
    assert s.count(x)==1,x
    return s.replace(x,y)
def output(p,s):
    compile(s,str(p),'exec')
    p.open('x',encoding='utf8',newline='\n').write(s)
def patch(en,z):
    # No side channel. The only setter is a reduced scout. Every other site passes zero.
    en=one(en,'self.b2, True, False)','self.b2, True, False, 0)')
    z=one(z,'int32, boolean, boolean))\ndef negamax','int32, boolean, boolean, int64))\ndef negamax')
    z=one(z,'b2, can_null, cut_node):','b2, can_null, cut_node, pending):')
    z=one(z,'b2, no, a_cut)','b2, no, a_cut, 0)')
    z=one(z,'b2, yes, c_cut)','b2, yes, c_cut, adjustment)')
    z=one(z,'    improving = False','''    # TT and evaluation used the original scout depth. This affects this call only.
    depth += pending
    improving = False''')
    z=one(z,'SC_BAD_CAP = -50_000_000','''SC_BAD_CAP = -50_000_000


@njit(inline='always')
def scout_delta(depth, red, full, history_score, order_score):
    """Depth adjustment for eligible non-PV quiet scouts only."""
    if depth <= 5:
        return 1 if history_score >= 0 and red > 1 else 0
    if order_score >= SC_COUNTER:
        return 1 if red > 1 else 0
    return -1 if full - red > 1 else 0
''')
    z=one(z,'            c_cut = yes\n            if stage == 0:\n                c_depth = new_depth - red',
    '''            c_cut = yes
            adjustment = 0
            if stage == 0:
                c_depth = new_depth - red
                if (not is_root and not pv_node and excluded == 0 and not incheck
                        and not gives_check and is_quiet and 4 <= depth <= 8 and abs(alpha) <= 600):
                    adjustment = scout_delta(depth, red, new_depth, hscore, move_score)''')
    return en,z

def diagnostic(en,z):
    en=one(en,'        self.sinfo[:] = 0','''        self.sinfo[:] = 0
        self.sinfo[12] = self.probe_cap
        self.sinfo[13] = self.probe_on''')
    z=one(z,'SI_SIZE = 12','SI_SIZE = 18')
    z=one(z,'    sinfo[SI_CHECK] += 1','''    if sinfo[12] and sinfo[SI_NODES]>=sinfo[12]:
        sinfo[SI_STOP]=1
        return
    sinfo[SI_CHECK] += 1''')
    z=one(z,'    depth += pending','''    if pending:
        if incheck or excluded or pv_node or is_root or depth+pending<1:
            raise ValueError("bad depth adjustment")
        sinfo[16 + int(pending>0)] += 1
    depth += pending''')
    z=one(z,'                    adjustment = scout_delta(depth, red, new_depth, hscore, move_score)',
'''                    if sinfo[13]:
                        adjustment = scout_delta(depth, red, new_depth, hscore, move_score)
                        if adjustment:
                            sinfo[14 + int(adjustment>0)] += 1
                            if not 1<=c_depth+adjustment<new_depth:
                                raise ValueError("outside scout range")''')
    return en,z
def source():
    ref=read(F/'sha256.json')
    pinned={p.split('/')[1]:h for p,h in ref.items() if p.startswith('fast/')}
    assert len(pinned)==7 and pinned['weights.npz']=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    for p,h in pinned.items():assert sha(Z/p)==h,p
    results=read(A/'result-sha256.json')
    for p,h in results.items():assert sha(A/p)==h,p
    assert sha(A/'fit.json')=='d163d3ecc0ff760dca02aae2f87b1e5503b763640dd826f8fa62fd98a22b8be2'
    fit=read(A/'fit.json')
    assert fit['tree']==['depth',5,['history',-1,0,2],['special',0,1,2]]
    for p,h in fit['lock'].items():assert sha(A/p)==h,p
    assert read(A/'held.json')['passed']
    root=sha(A/'roots.json')
    assert read(A/'inputs.json')['local']['roots.json']==root
    return dict(source='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 + Test 13',pinned=pinned,roots=root,results=results)
def lock():
    m=source()
    m['files']={p.relative_to(R).as_posix():sha(p) for p in [R/'build.py',R/'PLAN.md',R/'verify.py',R/'timed.py',
        *[R/name/f for f in m['pinned'] for name in ('trial','probe')]]}
    return m
def build():
    m=source()
    a,b=patch((Z/'zengine.py').read_text(encoding='utf8'),(Z/'zsearch.py').read_text(encoding='utf8'))
    for name,(en,z) in [('trial',(a,b)),('probe',diagnostic(a,b))]:
        t=R/name
        t.mkdir()
        for fn in m['pinned']:
            if fn=='zengine.py':output(t/fn,en)
            elif fn=='zsearch.py':output(t/fn,z)
            else:shutil.copyfile(Z/fn,t/fn)
        assert sorted(f for f,h in m['pinned'].items() if sha(t/f)!=h)==['zengine.py','zsearch.py']
    save(R/'lock.json',lock())
    print('frozen',sha(R/'lock.json'))
if __name__=='__main__':build()
