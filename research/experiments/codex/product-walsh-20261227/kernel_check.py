"""Check reductions on real and adversarial data before spending GPU time."""
from pathlib import Path
import sys,os,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from adapt import R,D,sha,read,put,EIGHT,EVIDENCE
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
import zdense as z
import parity

def reference(a,b,d,p,o,u):
    def products(v):
        v=np.clip(v.astype(np.int64),0,255)
        return v[:512]*v[512:]
    x=np.r_[products(a),products(b)]
    raw=int(x@d[:-1])+int(d[-1])*65025
    # Independent and unpermuted. The unit number selects a sign pattern.
    y=p.astype(np.int64)*(x//512)
    q=y.reshape(8,32,4,8).sum((1,3))
    first,second,third,fourth=q.T
    v=np.r_[first+second+third+fourth, first-second+third-fourth,
            first+second-third-fourth, first-second-third+fourth]+o
    h=np.clip((v+64)//128,0,255)
    return raw+int((h*h)@u)

def run():
    assert __debug__ and z.AVX2
    rng=np.random.default_rng(27122632)
    source=D/'fast/run-4/epoch-4.npz'
    assert sha(source)==EIGHT and sha(source.parent/'verified.json')==EVIDENCE
    # The first eight units have exactly the parent mapping.
    prior=read(source.parent/'verified.json')['scores']['dense8']
    exact=parity.measure(source)
    assert all(exact[k]==prior[k] for k in exact)
    data=dict(np.load(source,allow_pickle=False))
    d=data['w2'].reshape(8,-1)
    cases=0
    for mode in ('trained','extreme','random'):
        if mode=='trained':
            p=data['projection']
            o=np.pad(data['offset'],((0,0),(0,24)))
            u=np.pad(data['final'],((0,0),(0,24)))
        elif mode=='extreme':
            p=np.full((8,8,1024),127,np.int8)
            p[1::2]*=-1
            o=np.full((8,32),65280,np.int32)
            o[2::4]*=-1
            u=np.full((8,32),32767,np.int16)
            u[1::2]=-32768
        else:
            p=rng.integers(-127,128,(8,8,1024),np.int8)
            o=rng.integers(-20000,50001,(8,32),np.int32)
            u=rng.integers(-32768,32768,(8,32),np.int16)
        buf=z.pack(data['w1'],d.ravel(),p,o,u).reshape(8,-1)
        assert buf.shape==(8,5232)
        for i in range(8):
            for j in range(32):
                if j<4:
                    a,b=np.full((2,1024),[-32768,0,255,32767][j],np.int16)
                elif j<8:
                    a,b=np.zeros((2,1024),np.int16)
                    a.reshape(-1,4,8)[:,j-4]=255
                    b.reshape(-1,4,8)[:,j-4]=235
                else:
                    a,b=rng.integers(-128,381,(2,1024),np.int16)
                y=reference(a,b,d[i],p[i],o[i],u[i])
                assert z.paired(a,b,buf[i],1024)==z.scalar(a,b,buf[i])==y,(mode,i,j)
                cases+=1
    report=dict(checked=cases,parent=exact,kernel=sha(R/'zdense.py'),script=sha(Path(__file__)),
                seed=27122632,python=sys.version.split()[0],numpy=np.__version__,stride=z.STRIDE)
    put('kernel.json',json.dumps(report,sort_keys=True,indent=2)+'\n')
    print('Passed',cases,'mixed cases and',exact['exact'],'parent scores.')

if __name__=='__main__':run()
