"""Sage 32-unit readout from eight rows, based on the frozen eight-unit fit."""
import hashlib
import json
from pathlib import Path

R=Path(__file__).resolve().parent
D=R.parent/'net4-product-dense-fit'
B=R.parent/'net4-product1024'
T=R.parent/'net4-product-dense'
LOCK='890b1480a7f9f959211df2045387981214b7a8949892dee65e3886b0c9ae408b'
WORKER='3b4a5dae4cfdf8487b9bd8018c29c002cc9ff492b51410a8a4c90817a5270f37'
EIGHT='63ade73e27df9f834624c9fdfc5683bb655efaff8f1e210ab07524cdf7042a85'
EVIDENCE='2049a70cd512a47a2a26d58e8f01bda557d83f6f24d29457aeaaaa41156c9f63'
BASE='d2e50a8d8bb80e8872222d0640cad9b9f37dd8c33f2d444d0e54f841cb014f08'
FAST='0cf10700f26691d2b4cf16ab58cf0960f0bec542810cd9f0da9712e712a0d579'
NETWORK='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(n,data):
    p=R/n
    p.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(data,str):data=data.encode()
    if n.endswith('.py'):compile(data,n,'exec')
    if not p.exists():
        with p.open('xb') as f:f.write(data)
    assert not p.is_symlink() and p.read_bytes()==data,n

def once(s,old,new):
    assert s.count(old)==1,(old,s.count(old))
    return s.replace(old,new)

def between(s,start,end,new):
    a=s.index(start)
    return s[:a]+new+s[s.index(end,a):]

def local(s):
    return 'import sys\nfrom pathlib import Path\nsys.path.insert(0,str(Path(__file__).resolve().parent))\n'+s

def trainer(s):
    s=once(s,'torch.full((8,8),.25)','torch.full((8,32),.25)')
    s=once(s,'torch.zeros(8,8)','torch.zeros(8,32)')
    s=between(s,'    # All 64 rows','    p,b,v=', '''    # Four disjoint products per row. The four signed sums cover every
    # feature exactly once, so FP32 is exact on the deployment grid.
''')
    s=between(s,'    h=torch.nn.functional.linear','    if net.qat:', '''    groups=x.view(-1,32,4,8).permute(2,0,1,3).reshape(4,-1,256)
    weights=p.view(64,32,4,8).permute(2,0,1,3).reshape(4,64,256)
    raw=torch.bmm(groups,weights.transpose(1,2))
    ids=8*bk[:,None]+torch.arange(8,device=bk.device)
    a1,b1,c1,d1=raw.gather(2,ids.expand(4,-1,-1)).unbind(0)
    a2,b2,c2,d2=a1+c1,b1+d1,a1-c1,b1-d1
    h=torch.cat((a2+b2,a2-b2,c2+d2,c2-d2),dim=1)+b[bk]
''')
    s=once(s,'without a custom backward or matrix multiply','with an explicit sign matrix')
    s=between(s,'    # One unit at a time','    if net.qat:', '''    # Construct all four signs explicitly from the group subtotals.
    transform=f.new_tensor([[1,1,1,1],[1,-1,1,-1],[1,1,-1,-1],[1,-1,-1,1]])
    columns=[]
    for j in range(8):
        tmp=(f*p[:,j,:][bk]).reshape(-1,32,4,8)
        columns.append(tmp.sum((1,3)))
    z=(transform @ torch.stack(columns,dim=2)).reshape(-1,32)+b[bk]
''')
    return s

def kernel(s):
    s=once(s,'eight outgoing coefficients, eight int32 biases','32 outgoing coefficients, 32 int32 biases')
    s=once(s,'BYTE_START = 1056','BYTE_START = 1136')
    s=once(s,'STRIDE = 5152','STRIDE = 5232')
    s=s.replace('shape != (8, 8)','shape != (8, 32)')
    s=once(s,'1028:1036','1028:1060')
    s=once(s,'1036:1052','1060:1124')
    s=once(s,"        hadd = op('phadd.d', vec, vec)","""        hadd = op('phadd.d', vec, vec)
        hsub = op('phsub.d', vec, vec)""")
    s=between(s,'        # Horizontal sums','        ans = i64(0)', '''        # The pack interleaves 8-value groups in order 0,2,1,3. The
        # first horizontal add forms one sum per group per projection.
        # For each of eight rows expose four orthogonal signed sums.
        r = result[2:]
        subtotal = [hadd(r[i], r[i+1]) for i in (0, 2, 4, 6)]
        total = b.add(b.sext(result[0], wide), b.sext(result[1], wide))
        for group, op2 in enumerate((hadd, hsub)):
            x = op2(subtotal[0], subtotal[1])
            y = op2(subtotal[2], subtotal[3])
            lo = b.shuffle_vector(x, y, ir.Constant(vec, [0,1,2,3,8,9,10,11]))
            hi = b.shuffle_vector(x, y, ir.Constant(vec, [4,5,6,7,12,13,14,15]))
            for j, v in enumerate((b.add(lo, hi), b.sub(lo, hi))):
                index = 2*group+j
                bias = load(w, i64(1060+16*index), vec)
                u = b.add(v, b.add(bias, const(vec, 64)))
                h = clip(b.ashr(u, const(vec, 7)))
                weights = b.sext(load(w, i64(1028+8*index), short), vec)
                adj = b.mul(b.mul(h, h), weights)
                total = b.add(total, b.sext(adj, wide))
''')
    s=once(s,'    for j in range(8):\n        v = np.int64(bias[518+j])',
        '    for j in range(32):\n        v = np.int64(bias[530+j])')
    s=once(s,'            v += (p >> 9)*proj[2*BYTE_START + 256*(k >> 5) + 32*j + slot]',
        '''            factor = (p >> 9)*proj[2*BYTE_START + 256*(k >> 5) + 32*(j & 7) + slot]
            overlap = (j >> 3) & (k >> 3)
            v += -factor if overlap == 1 or overlap == 2 else factor''')
    return s

def common(s):
    s=once(s,'sage-k8-product1024-dense8\',projection_width=8,',
           "sage-k8-product1024-walsh32',projection_width=8,projection_outputs=32,")
    s=once(s,'W=256, bias=32640','W=256 with signs (-1)^popcount((unit>>3)&(feature>>3)), bias=32640')
    return once(s,"                z=(pairs[ix]//512) @ wz['projection'][bucket].astype(np.int64).T+wz['offset'][bucket]",
        """                w=wz['projection'][bucket].astype(np.int64)
                if wz['offset'].shape==(8,32):
                    patterns=np.array([[1,1,1,1],[1,-1,1,-1],[1,1,-1,-1],[1,-1,-1,1]])
                    masks=np.tile(np.repeat(patterns,8,axis=1),32)
                    w=(w[None]*masks[:,None]).reshape(32,1024)
                z=(pairs[ix]//512)@w.T+wz['offset'][bucket]""")

def oracle(s):
    return once(s,'            u=e.projection[bucket] @ (x//512)+e.offset[bucket]',
        '''            grouped=(e.projection[bucket].astype(np.int64)*(x//512)).reshape(8,32,4,8).sum((1,3))
            a,c,d,f=grouped.T
            u=np.r_[a+c+d+f,a-c+d-f,a+c-d-f,a-c-d+f]+e.offset[bucket]''')

def parity(s):
    return once(s,"    packed=ze.pack",'''    if f.shape==(8,8):
        assert o.shape==(8,8)
        f=np.pad(f,((0,0),(0,24)))
        o=np.pad(o,((0,0),(0,24)))
    packed=ze.pack''')

def preflight(s):
    s=once(s,'torch.linspace(-.19,.19,64,device=',"torch.linspace(-.19,.19,256,device=")
    s=once(s,'.reshape(8,8))','.reshape(8,32))')
    return s

def assess(s):
    s=once(s,"arms={'product1024':ref,'dense8':path}",'''from adapt import D,EIGHT,EVIDENCE
eight=D/'fast/run-4/epoch-4.npz'
assert t.sha(eight)==EIGHT and t.sha(eight.parent/'verified.json')==EVIDENCE
arms={'product1024':ref,'dense8':eight,'walsh32':path}''')
    return local(once(s,"    prev[tag]=(mae,sq)","""    if tag=='dense8':
        assert y.tolist()==t.read(eight.parent/'verified.json')['scores'][tag]['per_row']
    prev[tag]=(mae,sq)"""))

def seal(s):
    s=once(s,'BASE,FAST,COST,NETWORK,RUNTIME','BASE,FAST,EIGHT,NETWORK,EVIDENCE')
    s=once(s,"'../net4-product-dense/assessment.json']","""'../net4-product-dense/assessment.json','../net4-product-dense-fit/ready.json',
            '../net4-product-dense-fit/fast/ready.json','../net4-product-dense-fit/fast/run-4/epoch-4.npz',
            '../net4-product-dense-fit/fast/run-4/verified.json']""")
    s=once(s,'    rebuild()',"""    rebuild()
    kernel=read(R/'kernel.json')
    assert kernel['kernel']==sha(R/'zdense.py') and kernel['script']==sha(R/'kernel_check.py')
    assert kernel['checked']==768 and kernel['parent']['exact']==837 and kernel['parent']['sha256']==EIGHT""")
    return local(once(s,'units=8)','units=32,projection_rows=8)'))

def pipeline(s):
    return local(once(s,"{'product1024','dense8'}","{'product1024','dense8','walsh32'}"))

def main():
    assert __debug__ and R!=D and sha(D/'ready.json')==LOCK and sha(D/'fast/ready.json')==WORKER
    assert sha(D/'fast/run-4/epoch-4.npz')==EIGHT and sha(D/'fast/run-4/verified.json')==EVIDENCE
    assert read(D/'fast/ready.json')['parent']==LOCK
    manifest=read(D/'ready.json')['files']
    manifest.update({'fast/'+n:h for n,h in read(D/'fast/ready.json')['files'].items()})
    copy=('train_cuda.py','sl_spec.py','check_data.py','cache-check.json','audit.json','test.json','zboard.py',
          'zeval.py','zpaired.py','fast/blocks.json','fast/cache.py','fast/worker.py','fast/sparse.py','fast/sparse.cu')
    transform={'dense_train.py':trainer,'zdense.py':kernel,'nnue_common.py':common,
               'oracle.py':oracle,'deltas.py':local,'parity.py':parity,'preflight.py':preflight,
               'assess.py':assess,'seal.py':seal,'pipeline.py':pipeline}
    for name in [*copy,*transform]:
        assert sha(D/name)==manifest[name],name
        data=(D/name).read_bytes()
        put(name,transform[name](data.decode().replace('\r\n','\n')) if name in transform else data)
    sources={n:manifest[n] for n in [*copy,*transform]}
    put('sources.json',json.dumps(dict(source=LOCK,worker=WORKER,dense=EIGHT,prior=EVIDENCE,
                                      files=sources),sort_keys=True,indent=2)+'\n')
    print('Prepared the 32-unit Sage sources. No training.')

if __name__=='__main__':main()
