"""Build only a separate, instrumented copy. No production source writes."""
import json, hashlib, shutil
from pathlib import Path
R=Path(__file__).resolve().parent
D=R/'probe'
F=R.parent/'net4-width512-fast'
A=R.parent/'net4-width512-adaptive'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf-8'))
def save(p,v):p.open('x',encoding='utf8',newline='\n').write(json.dumps(v,indent=2,sort_keys=True)+'\n')
def output(p,s):
    compile(s,str(p),'exec')
    p.open('x',encoding='utf-8',newline='\n').write(s)
def splice(s,b,a):
    assert s.count(b)==1,b
    return s.replace(b,a)
def make():
    raw=read(F/'sha256.json')
    expected={f:v for f,v in raw.items() if f.startswith('fast/')}
    assert set(expected)==set('fast/'+x for x in 'agent.py sl_spec.py weights.npz zboard.py zengine.py zeval.py zsearch.py'.split())
    assert expected['fast/weights.npz']=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    for f,h in expected.items():assert sha(F/f)==h,f
    assert sha(A/'roots.json')==read(A/'sha256.json')['roots.json']=='b3dd11085981e5102a5fd7453bfe976a4ca58990b8b0eac893b09ac260640a45'
    roots=[{k:t[k] for k in ('group','i','root','ret','it','nodes')} for t in read(A/'roots.json')]
    assert len(roots)==len({(t['group'],t['i']) for t in roots})==120
    assert sum(t['group']=='A' for t in roots)==48 and sum(t['group']=='B' for t in roots)==72
    assert len({t['root']['fen'] for t in roots})==120
    en=splice((F/'fast/zengine.py').read_text('utf8'),'        self.sinfo[:] = 0','''        self.sinfo[:] = 0
        self.sinfo[12] = self.probe_cap
        self.sinfo[13] = self.probe_on''')
    # Ensure journal is allocated even if an external warmup is called.
    en=splice(en,'self.tt = np.zeros(2 * size, dtype=np.int64)','self.tt = np.zeros(zs.JBASE+3*1000000+1,dtype=np.int64)')
    zs=splice((F/'fast/zsearch.py').read_text('utf8'),'SI_SIZE = 12','JBASE = 2*TT_SIZE\nSTRIDE = 64\nSI_SIZE = 32+STRIDE*20000')
    for mark,ins in [
        ('    tt[2 * idx] = (key & KEY_HI) | (raw_eval & 0xFFFF)',"""    if tt[JBASE]>0:
        jj=JBASE+tt[JBASE]
        if jj+2>=len(tt):
            raise ValueError('journal overflow')
        tt[jj]=2*idx
        tt[jj+1]=tt[2*idx]
        tt[jj+2]=old
        tt[JBASE]+=3"""),
        ('    sinfo[SI_CHECK] += 1',"""    if sinfo[12]>0 and sinfo[SI_NODES]>=sinfo[12]:
        sinfo[SI_STOP]=1
        return"""),
        ('    improving = False',"""    if len(sinfo)==32 and sinfo[16]==ply and sinfo[SI_NODES]==1 and not incheck and excluded==0:
        sinfo[18]=1
        sinfo[19]=raw
        sinfo[20]=ss[row,SS_EVAL]
        sinfo[21]=static_eval
        sinfo[22]=tt_flag
        sinfo[23]=tt_depth
        depth+=sinfo[17]"""),
        ('        while True:\n            c_depth = new_depth',(R/'shadow.py.inc').read_text('utf8').rstrip()),
        ('            if sinfo[SI_STOP] or score <= alpha:',"""            if obs:
                if stage==0:
                    sinfo[obs+27]=score
                    sinfo[obs+28]=sinfo[SI_NODES]-root_n0
                sinfo[obs+29]=score
                sinfo[obs+30]=sinfo[SI_NODES]-root_n0
                sinfo[obs+31]=sinfo[SI_STOP]""")]:
        zs=splice(zs,mark,ins+'\n'+mark)
    compile(zs,'zsearch.py','exec')
    D.mkdir()
    (R/'rows').mkdir()
    for f in expected:
        if Path(f).name not in ('zsearch.py','zengine.py'):shutil.copyfile(F/f,D/Path(f).name)
    output(D/'zsearch.py',zs)
    output(D/'zengine.py',en)
    save(R/'roots.json',roots)
    files=[*D.iterdir(),*(R/f for f in ('roots.json','make.py','collect.py','PLAN.md','shadow.py.inc'))]
    save(R/'inputs.json',dict(base='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 + T13',T13=expected,
                              adaptive=sha(A/'roots.json'),local={f.relative_to(R).as_posix():sha(f) for f in files}))
if __name__=='__main__':make()
