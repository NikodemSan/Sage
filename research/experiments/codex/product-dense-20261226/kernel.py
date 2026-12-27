"""One isolated assertion and throughput check on loaded runtime data."""
from pathlib import Path
import hashlib, json, sys, os, time
R=Path(__file__).resolve().parent
P=R.parent/'net4-product-integer'
assert hashlib.sha256((P/'trial/zpaired.py').read_bytes()).hexdigest()=='d88f4d1a3c168557ccac988f710d129320fc6f3f1cfdce659364889db9e516b5'
sys.path.insert(1,str(P/'trial'))
sys.path.insert(2,str(P))
from resource_lane import pin
lane=pin(8,False)
import numpy as np, zdense, zpaired, numba, llvmlite
from numba import njit

@njit
def loop(x,packed,reps,dense):
    s=np.int64(0)
    stride=zdense.STRIDE if dense else 1028
    for _ in range(reps):
        for i in range(len(x)):
            offset=(i%8)*stride
            row=packed[offset:offset+stride]
            if dense:s+=zdense.paired(x[i,0],x[i,1],row,1024)
            else:s+=zpaired.paired(x[i,0],x[i,1],row,1024)
    return s

def main():
    assert __debug__ and zdense.AVX2
    source=P/'trial/weights.npz'
    digest=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
    assert digest(source)=='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
    net=np.load(source)
    rng=np.random.default_rng(26122602)
    v=net['w2'].reshape(8,1025).astype(np.int64)
    packed=zpaired.pack(net['w1'],net['w2'])
    W=rng.integers(-127,128,(8,8,1024),dtype=np.int8)
    B=rng.integers(-50000,50000,(8,8),dtype=np.int32)
    F=rng.integers(-32768,32768,(8,8),dtype=np.int16)
    W[0,0::2]=127
    W[0,1::2]=-127
    B[1,:4]=-(2**30-1)
    B[1,4:]=2**30-1
    W[2]=0
    B[2]=np.array([-65,-64,63,64,32640-65,32640-64,32640,32641])
    F[3,:4]=-32768
    F[3,4:]=32767
    d=zdense.pack(net['w1'],net['w2'],W,B,F)
    for what in range(3):
        a,b,c=W.copy(),B.copy(),net['w2'].copy()
        if what==0:a[0,0,0]=-128
        if what==1:b[2,7]=-2**30
        if what==2:c[:1024]=32767
        try:zdense.pack(net['w1'],c,a,b,F)
        except ValueError:pass
        else:raise AssertionError('unsafe range accepted')
    saved=hashlib.sha256()
    changed=0
    count=0
    for block in range(12):
        x=rng.integers(-370,460,(1024,2,1024),dtype=np.int16)
        if block==0:
            x[:16]=-32768
            x[16:32]=32767
            x[32:48]=0
            x[48:64]=255
            x[64:128]=rng.choice(np.array([-1,0,1,2,127,128,179,254,255,256,257],np.int16),size=x[64:128].shape)
        a=np.clip(x.astype(np.int64),0,255)
        p=(a[:,:,:512]*a[:,:,512:]).reshape(-1,1024)
        total=np.empty(len(x),np.int64)
        for j in range(8):
            subset=p[j::8]
            direct=subset @ v[j,:1024]+65025*v[j,-1]
            u=(subset//512) @ W[j].astype(np.int64).T+B[j]
            h=np.clip((u+64)//128,0,255)
            y=direct+h**2 @ F[j].astype(np.int64)
            changed+=int((direct!=y).sum())
            total[j::8]=y
        for i,z in enumerate(x):
            off=(i%8)*zdense.STRIDE
            row=d[off:off+zdense.STRIDE]
            assert total[i]==zdense.scalar(z[0],z[1],row)==zdense.paired(z[0],z[1],row,1024),i
            count+=1
        saved.update(total.tobytes())
    assert changed>10000
    asm=zdense.paired.inspect_asm(zdense.paired.signatures[0])
    ops={s:asm.count(s) for s in ('vpmaddubsw','vpmaddwd','vpaddd','vphaddd')}
    assert ops['vpmaddubsw']>=8 and ops['vpmaddwd']>=10
    x=x[:128].copy()
    vals=[loop(x,packed,1,False),loop(x,d,1,True)]
    assert vals[1]==int(total[:128].sum())
    ns=[[],[]]
    for i in range(12):
        for arm in ((0,1) if i%2==0 else (1,0)):
            start=time.perf_counter_ns()
            z=loop(x,[packed,d][arm],2048,bool(arm))
            elapsed=time.perf_counter_ns()-start
            assert z==vals[arm]*2048
            ns[arm].append(elapsed/(len(x)*2048))
    rec=dict(count=count,changed=changed,digest=saved.hexdigest(),ops=ops,lane=lane,ns=ns,
        versions=[sys.version.split()[0],np.__version__,numba.__version__,llvmlite.__version__],
        hashes={n:digest(R/n) for n in ('zdense.py','kernel.py','COST.md')})
    f=R/f'kernel-{sys.version_info.minor}.json'
    with f.open('x') as g:json.dump(rec,g,sort_keys=True)
    print(count,changed,ops,'median ns',np.median(ns,axis=1),saved.hexdigest(),flush=True)

if __name__=='__main__':main()
