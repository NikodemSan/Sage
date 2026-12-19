from features import *
from compression import zstd
from time import monotonic

from scipy.linalg.blas import ssyrk
start=monotonic()
blocks=read(W/'fast/blocks.json')
M=np.zeros((1036,1036),np.float64)
B=np.zeros(1036,np.float64)
seen=0
for k in range(3):
    rec=blocks[f'{k}-00.bin']
    d=(S/'fast/blocks'/rec['file']).read_bytes()
    assert hashlib.sha256(d).hexdigest()==rec['zip']
    buf=zstd.decompress(d)
    assert hashlib.sha256(buf).hexdigest()==rec['plain']
    rows=np.frombuffer(buf,'<i2').reshape(-1,36)[::8]
    rows=rows[abs(rows[:,32]*.32)<=400]
    for j in range(0,len(rows),32768):
        a=rows[j:j+32768]
        x,v=features(a)
        y=(a[:,32]*.32-v[:,0]).clip(-300,300)
        B+=x.T@y.astype('f')
        G=ssyrk(1.,x.T)
        M+=G+np.triu(G,1).T
    seen+=len(rows)
    print(k,len(rows),monotonic()-start,flush=True)
np.savez('stats.npz',M=M,B=B,n=seen)
w={}
for name,n in [('cal',16),('psq',784),('att',1036)]:
    w[name]=np.linalg.solve(M[:n,:n]+256*np.eye(n),B[:n])
np.savez('probes.npz',**w)
print('done',seen,monotonic()-start)

