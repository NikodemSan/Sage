"""Classify the native inner loops without cold imports or live Sage searches."""
import os,sys,ctypes,ast,collections,hashlib,time,json,re
from pathlib import Path
P=Path(__file__).resolve().parent
C=P.parent/'net4-product1024-group-cost'
assert __debug__
assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<6))
os.environ.update(OPENBLAS_NUM_THREADS='1',NUMBA_NUM_THREADS='1',OMP_NUM_THREADS='1')
import numpy as np,numba as nb
QA,QB=255,4096
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def get(path,name,expected=None):
    if expected:assert expected==sha(path)
    tree=ast.parse(path.read_text())
    fn,=[v for v in tree.body if isinstance(v,ast.FunctionDef) and v.name==name]
    fn.decorator_list=[]
    env=dict(np=np,QA=255,QB=4096)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),str(path),'exec'),env)
    return nb.njit(fastmath=True,nogil=True,cache=False,error_model='numpy')(env[name])
def make():
    assert sha(C/'sha256.json')=='82397f110fafc22760c14ea9ac4c06ac6e5fb6c5dc04e4352da4fd09e497fdd3'
    mf=json.loads((C/'sha256.json').read_bytes())
    return {name:get(C/'product/zeval.py',name,mf['product/zeval.py']) for name in ('output_dot','grouped_dot')}
def show(f,key):
    a=f.inspect_asm(f.signatures[0]).split('.globl')[1].split('.globl')[0]
    instr=[line.strip().split()[0] for line in a.splitlines() if line.startswith('\t') and not line.strip().startswith('.') and line.strip()]
    types=collections.Counter(instr)
    detail={k:int(v) for k,v in types.items() if any(r in k for r in ('fma','mul','addp','pmax','pmin','vpdp','cvtdq','padd','maxs','mins'))}
    print(key,len(instr),'ymm',a.count('ymm'),'zmm',a.count('zmm'),detail)
    out=P/(key+'.txt')
    data=re.sub(r'0x[0-9a-fA-F]{10,}','<address>',a)
    if not out.exists():out.open('x').write(data)
    return detail
def main():
    funcs=make()
    if len(sys.argv)>1:funcs['sliced']=get(P/'lane.py','grouped_dot')
    rng=np.random.default_rng(498)
    us=rng.integers(-400,400,(128,1024),dtype=np.int32)
    them=rng.integers(-400,400,(128,1024),dtype=np.int32)
    w=rng.integers(-384,385,8*2081).astype(np.float64)
    w.reshape(8,2081)[:,2048:2064]+=900
    norm=(us.clip(0,255)[:,:512]*us.clip(0,255)[:,512:])
    opp=(them.clip(0,255)[:,:512]*them.clip(0,255)[:,512:])
    pairs=np.concatenate((norm,opp),axis=1).astype(np.int64)
    head=w.astype(np.int64).reshape(8,2081)[np.arange(128)%8]
    ideal=(pairs*head[:,:1024]).sum(1)
    mixed=(pairs*head[:,1024:2048]).reshape(128,2,16,32).sum(axis=(1,3))+head[:,2048:2064]*255**2
    act=np.clip((mixed+522240)//1044480,0,255)
    corrected=ideal+head[:,-1]*65025+(act*act*head[:,2064:2080]).sum(axis=1)
    runs={}
    for key,f in funcs.items():
        legacy=key=='output_dot'
        @nb.njit(nogil=True)
        def it(u,v,h,n,out):
            for i in range(n):
                k=i%128
                a=(k%8)*2081
                if legacy:out[k]=f(u[k],v[k],h[a:a+512],h[a+512:a+1024],1024)
                else:out[k]=f(u[k],v[k],h,a)
        out=np.empty(128,np.int64)
        it(us,them,w,128,out)
        assert np.array_equal(out,ideal if legacy else corrected)
        show(f,key)
        runs[key]=it
    ns={k:[] for k in funcs}
    n=128*300
    for turn in range(10):
        for key in (list(runs) if turn%2==0 else reversed(list(runs))):
            start=time.perf_counter_ns()
            runs[key](us,them,w,n,out)
            ns[key].append(round((time.perf_counter_ns()-start)/n,1))
            assert np.array_equal(out,ideal if key=='output_dot' else corrected)
    print(ns,{k:np.median(v) for k,v in ns.items()})
if __name__=='__main__':main()
