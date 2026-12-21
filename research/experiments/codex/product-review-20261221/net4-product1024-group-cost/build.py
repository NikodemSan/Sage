"""Isolated grouped nonlinear readout over all 1024 current product values."""
import os,json,hashlib,shutil
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
R=Path(__file__).resolve().parent
C=R.parent/'net4-product1024-cross-cost'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert __debug__
assert sha(C/'sha256.json')=='b329e5cec37726d0ca7a9f61076d23eacd029077bdcc97cdcfea1b0106333ba7'
src=json.loads((C/'sha256.json').read_bytes())
pins={}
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
    i=s.index(a)
    j=s.index(b,i)
    return s[:i]+t+s[j:]
def evaluator(s):
    marker='@fixed((int8[::1], int32[::1], int64, int32[:, ::1], int32[:, ::1], int32[:, :, ::1], int64, int16[:, ::1], float64[::1], int32))\ndef evaluate'
    s=edit(s,marker,'''@fixed((int32[::1], int32[::1], float64[::1], int64), fastmath=True)
def grouped_dot(us,them,w,off):
    """Integer sums in binary64. All intermediate magnitudes are below 2**53."""
    total=w[off+2080]*(QA*QA)
    for g in range(16):
        z=w[off+2048+g]*(QA*QA)
        direct=0.0
        for j in range(32):
            k=g*32+j
            a=min(QA,max(0,us[k]))
            b=min(QA,max(0,them[k]))
            c=min(QA,max(0,us[k+512]))
            d=min(QA,max(0,them[k+512]))
            left=float(a*c)
            right=float(b*d)
            direct+=left*w[off+k]+right*w[off+512+k]
            z+=left*w[off+1024+k]+right*w[off+1536+k]
        q=(min(QA*QA*QB,max(0,np.int64(z)))+(QA*QB)//2)//(QA*QB)
        total+=direct+float(q*q)*w[off+2064+g]
    return np.int64(total)

'''+marker)
    return patch(s,'    out=512 if h==1024 else h','    result=base+', '''    bucket=min(7,max(0,(count-2)//4))
    if h==1024:
        total=grouped_dot(acc[ply,side],acc[ply,side^1],w2,bucket*2081)
    else:
        offset=bucket*(2*h+1)
        total=np.int64(w2[offset+2*h])*QA*QA+output_dot(acc[ply,side],acc[ply,side^1],w2[offset:offset+h],w2[offset+h:offset+2*h],h)
''')
def driver(s):
    s=edit(s,'self.w2.shape!=(8200,)','self.w2.shape!=(16648,)')
    return edit(s,'requires the 1024 paired network and eight direct heads','requires the grouped Product 1024 network')
def clone(p):
    with np.load(p,allow_pickle=False) as f:d={k:f[k] for k in f.files}
    old=d['w2'].reshape(8,1025)
    new=np.zeros((8,2081),dtype=old.dtype)
    new[:,:1024]=old[:,:1024]
    new[:,-1]=old[:,-1]
    rng=np.random.default_rng(20122026)
    new[:,1024:2048]=rng.integers(-384,385,(8,1024))
    new[:,2048:2064]=rng.integers(256,1793,(8,16))
    d['w2']=new.ravel()
    d['metadata']=np.array(json.dumps(dict(clone_of=sha(p),purpose='grouped nonlinear runtime clone',trained=False)))
    np.savez(R/'product/weights.npz',**d)
def worker(s):
    return patch(s,"            q=trial.reshape(8,2049)","        assert np.array_equal(w,trial)",'''            q=trial.reshape(8,2081)
            assert not q[:,2064:2080].any() and np.all(q[:,2048:2064]>0) and q[:,1024:2048].any()
            trial=np.column_stack((q[:,:1024],q[:,-1])).ravel()
''')
def oracle(s):
    s=edit(s,'1024 channels with four terms per pair','1024 channels with sixteen group projections')
    s=patch(s,'    a=output.reshape','    readout=a.astype', '''    a=output.reshape(8,2081)
    if use_noise:
        rng=np.random.default_rng(20261220)
        a[:,2064:2080]+=rng.integers(-2200,2201,(8,16))
''')
    s=patch(s,'        def read(cross):','            g=(linear', '''        def read(use_groups):
            clipped=np.clip(norm[[colour,1-colour]],0,255)
            pair=clipped[:,:512]*clipped[:,512:]
            total=int(head[-1])*255**2 + int(pair.ravel()@head[:1024])
            if use_groups:
                z=(pair*head[1024:2048].reshape(2,512)).reshape(2,16,32).sum(axis=(0,2))
                z+=head[2048:2064]*255**2
                q=np.clip((2*z+255*4096)//(2*255*4096),0,255)
                total+=int(q**2@head[2064:2080])
''')
    return s
def report(s):
    s=edit(s,'equivalent four-term Product 1024','equivalent nonlinear grouped Product 1024')
    return edit(s,'>=-5','>=-7.5')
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
