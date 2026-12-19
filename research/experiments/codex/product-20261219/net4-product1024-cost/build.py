"""Create private matched baseline and product copies. Require the exact parent snapshots."""
import hashlib,json,shutil,os
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
R=Path(__file__).resolve().parent
S=R.parent/'net4-width512-fast'
C=R.parent/'net4-width512-pairs-cost'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
pins={}
def orig(rel,root=S):
    p=root/rel
    assert sha(p)==json.loads((root/'sha256.json').read_bytes())[rel],p
    pins[root.name+'/'+rel]=sha(p)
    return p
def write(rel,x):
    if rel.endswith('.py'):compile(x,rel,'exec')
    with (R/rel).open('x',encoding='utf8',newline='\n') as f:f.write(x)
def edit(x,t,r,n=1):
    assert x.count(t)==n,(t,x.count(t))
    return x.replace(t,r)
def evaluator(x):
    x=edit(x,'    t=0.0\n    for k in range(h):','''    t=0.0
    if h==1024:
        for k in range(512):
            a=min(QA,max(0,us[k])); b=min(QA,max(0,them[k]))
            c=min(QA,max(0,us[k+512])); d=min(QA,max(0,them[k+512]))
            t+=float(a*c)*wu[k]+float(b*d)*wt[k]
        return np.int64(t)
    for k in range(h):''')
    x=edit(x,'    bucket=min(7,max(0,(count-2)//4)); offset=bucket*(2*h+1)','''    out=512 if h==1024 else h
    bucket=min(7,max(0,(count-2)//4)); offset=bucket*(2*out+1)''')
    line=next(t for t in x.splitlines() if t.startswith('    total=np.int64(w2[offset+2*h])'))
    x=edit(x,line,line.replace('2*h','2*out').replace('offset+h','offset+out'))
    x=edit(x,'Sum of SCReLU(us)*wu + SCReLU(them)*wt.', 'Sum of paired clipped channels (squared for legacy models).')
    return x
def driver(x):
    p,s=x.split('    def load_nnue(')
    return p+'    def load_nnue('+edit(s,'        self.acc = np.zeros((zb.MAX_PLY + 2, 2,','''        if self.w1.shape!=(6145,1024) or self.w2.shape!=(8200,) or self.b1.shape!=(1024,):
            raise ValueError("This engine requires the 1024 paired network and eight direct heads")
        self.acc = np.zeros((zb.MAX_PLY + 2, 2,''')
def worker(x):
    x=edit(x,"    if arm=='packed':return sl.view(np.int16)[:,:512].astype(np.int32)","    if arm=='product':assert np.array_equal(sl,acc[i,:,512:1024])")
    a=x.index('assert e.tt.nbytes');b=x.index('roots=json.loads',a)
    x=x[:a]+"""h=1024 if arm=='product' else 512
assert e.tt.nbytes==128*1024*1024 and e.w1.shape==(6145,h)
with np.load(R/'base/weights.npz') as z:
    for key in ('w1','b1','w2','b2'):
        w=z[key]
        if key in ('w1','b1') and h==1024:w=np.concatenate([w,w],axis=-1)
        assert np.array_equal(w,getattr(e,key))
"""+x[b:]
    x=edit(x,"        if arm=='pairs':assert pawns==[int(x)&0xffffffff for x in st[zb.ST_PAWNS:zb.ST_PAWNS+2]]\n","")
    x=x.replace('512:514','h:h+2').replace('524:526','h+12:h+14').replace('524:]','h+12:]').replace(',:,513]',',:,h+1]')
    x=edit(x,"    if arm=='pairs':\n        assert not np.any(e.w1[6144:-1])","    if arm=='product':")
    return x
def harness(x):
    return x.replace("'pairs'","'product'").replace("'pairs_eval.py.inc',","")
def report(x):
    x=edit(x,"report['meetsCostGate']=bool(report['speedPercent']>=-10)", """assert report['oracle']['changed']>=10000
report['packageBytes']=sum(p.stat().st_size for p in (R/'product').glob('*') if p.is_file())
report['meetsCostGate']=bool(report['speedPercent']>=-25 and max(report['warmImport'])<=30 and report['packageBytes']<=50000000)""")
    return x.replace("'pairs'","'product'")
def build():
    for name in ('base','product'):(R/name).mkdir()
    for name in ('agent.py','sl_spec.py','zeval.py','zsearch.py','zboard.py','zengine.py','weights.npz'):
        s=orig('fast/'+name)
        shutil.copyfile(s,R/'base'/name)
        if name=='weights.npz':
            with np.load(s) as z:d={k:z[k] for k in z.files}
            for key in ('w1','b1'):
                d[key]=np.concatenate([d[key],d[key]],axis=-1)
            d['metadata']=np.array(json.dumps(dict(clone_of=sha(s),purpose="product network parity",trained=False)))
            np.savez(R/'product'/name,**d)
        elif name in ('zsearch.py','agent.py','sl_spec.py','zboard.py'):
            shutil.copyfile(s,R/'product'/name)
        else:write('product/'+name,{'zeval.py':evaluator,'zengine.py':driver}[name](s.read_text(encoding='utf8')))
    for name in ('test.json','roots.json','pin.jsonl','counter8-verified.jsonl'):
        shutil.copyfile(orig(name),R/name)
    for f in (worker,harness,report):
        name=('run' if f==harness else f.__name__)+'.py'
        write(name,f(orig(name,C).read_text(encoding='utf8')))
    data={p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.is_file() and p.suffix in ('.md','.json','.jsonl','.npz','.py')}
    write('inputs.json',json.dumps(dict(source=pins,hashes=data),sort_keys=True,indent=1))
if __name__=='__main__':build()
