import numpy as np,numba as nb,time,sys,ctypes
from pathlib import Path
assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),64)
QA=255
QB=4096
fixed=nb.njit
int32,int64,float64=nb.int32,nb.int64,nb.float64
@nb.njit
def bench(fn,us,them,w):
    t=0
    for j in range(30000):
        t+=fn(us[j%128],them[j%128],w,(j//500)%8)
    return t
for file in sys.argv[1:]:
    exec(Path(file).read_text())
    r=np.random.default_rng(8)
    us=r.integers(-300,100,(128,512),dtype=np.int32)
    for n in (3,7):
        z=dict(np.load('timing/pin/weights.npz'))
        z.update(j1=r.normal(0,.05,(8,n,1024)),jb1=np.full((8,n),.1),
            j2=r.normal(0,.35,(8,16,n)),jb2=np.full((8,16),.1),j3=r.normal(0,.05,(8,16)),jb3=np.zeros(8))
        w=pack(z)
        times=[]
        for k in range(5):
            s=time.perf_counter_ns()
            val=bench(joint_total,us,us[::-1].copy(),w)
            times.append(int((time.perf_counter_ns()-s)/30000))
        print(file,n,val,times)
    asm=joint_total.inspect_asm(joint_total.signatures[0])
    print({k:asm.count(k) for k in ('vfmadd','ps\t','ss\t','pd\t','sd\t','ymm','vgather')})
