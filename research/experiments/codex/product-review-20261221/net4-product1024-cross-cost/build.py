"""Isolated four-term output cost clone. No edits to the input folders."""
import os, json, hashlib, shutil
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
R=Path(__file__).resolve().parent
C=R.parent/'net4-product2048-cost'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert __debug__
assert sha(C/'sha256.json')=='c5e1560d66b690211c6086629e695f1e4f73e58e687aa250d709fa5dc0c28212'
src=json.loads((C/'sha256.json').read_bytes());pins={}
def checked(f):
    assert sha(C/f)==src[f],f
    pins[C.name+'/'+f]=src[f]
    return C/f
def text(f):return checked(f).read_text('utf8')
def put(f,s):
    if f.endswith('.py'):compile(s,f,'exec')
    with (R/f).open('x',encoding='utf8',newline='\n') as out:out.write(s)
def edit(s,a,b,n=1):
    assert s.count(a)==n,(a,s.count(a))
    return s.replace(a,b)
def patch(s,a,b,t):
    i=s.index(a);j=s.index(b,i)
    return s[:i]+t+s[j:]
def evaluator(s):
    s=edit(s,'out=512 if h==1024 else h','out=1024 if h==1024 else h')
    s=edit(s,'Sum of paired clipped channels','Within and across-perspective clipped products')
    return edit(s,'            t+=float(a*c)*wu[k]+float(b*d)*wt[k]',"""            t+=float(a*c)*wu[k]+float(b*d)*wt[k]
            t+=float(a*d)*wu[k+512]+float(b*c)*wt[k+512]""")
def driver(s):
    s=edit(s,'self.w2.shape!=(8200,)','self.w2.shape!=(16392,)')
    return edit(s,'requires the 1024 paired network and eight direct heads','requires Product 1024 with four terms per pair')
def clone(p):
    with np.load(p,allow_pickle=False) as f:d={k:f[k] for k in f.files}
    old=d['w2'].reshape(8,1025)
    new=np.zeros((8,2049),dtype=old.dtype)
    new[:,:512]=old[:,:512];new[:,1024:1536]=old[:,512:1024];new[:,-1]=old[:,-1]
    d['w2']=new.ravel()
    d['metadata']=np.array(json.dumps(dict(clone_of=sha(p),purpose='equivalent four-term cost clone',trained=False)))
    np.savez(R/'product/weights.npz',**d)
def worker(s):
    s=patch(s,"    if arm=='base':return acc","model=R/","    return acc[i,:,:1024]\n")
    s=edit(s,"h=2048 if arm=='product' else 1024","h=1024")
    return patch(s,'        if h==2048 and key','        assert np.array_equal(w,trial)',"""        if arm=='product' and key=='w2':
            q=trial.reshape(8,2049)
            assert not q[:,512:1024].any() and not q[:,1536:2048].any()
            trial=np.column_stack((q[:,:512],q[:,1024:1536],q[:,-1])).ravel()
""")
def oracle(s):
    s=edit(s,'for 2048 paired input features','for 1024 channels with four terms per pair')
    s=patch(s,'    if use_noise:','    tally=',"""    assert w.shape==(6145,1024) and not np.array_equal(w[:,:512],w[:,512:])
    output=e.w2.copy()
    a=output.reshape(8,2049)
    if use_noise:
        rng=np.random.default_rng(20122026)
        for start in (512,1536):a[:,start:start+512]+=rng.integers(-256,257,(8,512))
    readout=a.astype(np.int64)
    assert np.array_equal(a,readout)
""")
    s=edit(s,',w,e.w2,e.b2)',',w,output,e.b2)',2)
    s=patch(s,'        norm=acc','        for perspective',"""        norm=acc[ply,:,:1024].astype(np.int64)
""")
    s=patch(s,'        def read(v):','            g=(linear',"""        def read(cross):
            left=np.clip(norm[:,:512],0,255)
            right=np.clip(norm[:,512:],0,255)
            total=int(head[-1])*255**2
            for ix,turn in enumerate((colour,colour^1)):
                total+=int((left[turn]*right[turn])@head[ix*1024:ix*1024+512])
                if cross:total+=int((left[turn]*right[1-turn])@head[ix*1024+512:(ix+1)*1024])
""")
    s=edit(s,',ply,2048,len(ids)',',ply,1024,len(ids)')
    return s.replace('read(norm)','read(True)').replace('read(naive)','read(False)')
def report(s):
    s=edit(s,'equivalent Product 2048 clone','equivalent four-term Product 1024')
    return edit(s,'>=-20','>=-5')
def build():
    assert not (R/'inputs.json').exists()
    for name in ('base','product'):(R/name).mkdir()
    for f in ('agent.py','zengine.py','zboard.py','zeval.py','sl_spec.py','weights.npz','zsearch.py'):
        p=checked('base/'+f)
        shutil.copyfile(p,R/'base'/f)
        if f=='weights.npz':
            assert sha(p)=='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
            clone(p)
        elif f in ('zeval.py','zengine.py'):
            put('product/'+f,(evaluator if f=='zeval.py' else driver)(p.read_text('utf8')))
        else:shutil.copyfile(p,R/'product'/f)
    for n in ('test.json','roots.json','run.py'):shutil.copyfile(checked(n),R/n)
    for n,fn in [('worker.py',worker),('oracle.py',oracle),('report.py',report)]:put(n,fn(text(n)))
    extra=json.loads(text('inputs.json'))['otherBytes']
    data={p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.suffix in ('.md','.json','.py','.npz')}
    put('inputs.json',json.dumps(dict(hashes=data,otherBytes=extra,source=pins),indent=1,sort_keys=True))
if __name__=='__main__':build()

