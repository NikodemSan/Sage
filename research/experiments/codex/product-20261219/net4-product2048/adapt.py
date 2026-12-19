"""Conditional build for Product 2048 using the sealed T20 program and unchanged cached inputs."""
from pathlib import Path
import hashlib,json,re,shutil
R=Path(__file__).resolve().parent
S=R.parent/'net4-product1024'
C=R.parent/'net4-product2048-cost'
REF='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
AUDIT='283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(S/'ready.json')=='d2e50a8d8bb80e8872222d0640cad9b9f37dd8c33f2d444d0e54f841cb014f08'
assert sha(S/'fast/ready.json')=='0cf10700f26691d2b4cf16ab58cf0960f0bec542810cd9f0da9712e712a0d579'
assert sha(S/'fast/run-4/verified.json')==AUDIT
pins={}
def source(rel):
    p=S/rel
    assert sha(p)==read(p.parent/'ready.json')['files'][p.name],rel
    pins[rel]=sha(p)
    return p
def put(f,s):
    if f.endswith('.py'):compile(s,f,'exec')
    with (R/f).open('x',encoding='utf8',newline='\n') as fp:fp.write(s)
def swap(s,a,b,n=1):
    assert s.count(a)==n,(a,s.count(a))
    return s.replace(a,b)
def patch(s,a,b,repl):
    i=s.index(a);j=s.index(b,i+len(a))
    return s[:i]+repl+s[j:]
def sparse(s):
    s=swap(s,"'read_four',16384,512","'read_four',32768,512")
    s=swap(s,"'add_rows',32768,1024","'add_rows',131072,512")
    s=swap(s,"'head',32768,512","'head',65536,512")
    s=swap(s,"'reverse_head',1024,512","'reverse_head',2048,512")
    return s.replace('1024','2048')
def cuda(s):
    # Tile 2048 columns as four groups of 512 in backward and two in each head.
    # The four-float vector gather now reads one row per block. Remove unused kernels.
    s=s[s.index('extern "C" __global__ void add_rows'):]
    s=s[:s.index('extern "C" __global__ void skip_zero')]
    s=swap(s,'int row=blockIdx.x, k=threadIdx.x;', 'int row=blockIdx.x/4, k=threadIdx.x+512*(blockIdx.x%4);')
    s=swap(s,'int row=blockIdx.x*2+threadIdx.x/(WIDTH/4), k=threadIdx.x%(WIDTH/4);','int row=blockIdx.x, k=threadIdx.x;')
    i=s.index('// One column')
    a,s=s[:i],s[i:]
    s=s.replace('1024','2048').replace('512','1024')
    s=swap(s,'int r=blockIdx.x,k=threadIdx.x;', 'int r=blockIdx.x/2,k=threadIdx.x+512*(blockIdx.x%2);')
    s=swap(s,'int tile=blockIdx.x/2, side=blockIdx.x%2, k=threadIdx.x, c=k+side*1024;',
             'int tile=blockIdx.x/4, side=(blockIdx.x/2)%2, k=threadIdx.x+512*(blockIdx.x%2), c=k+side*1024;')
    return a+s
def model(s):
    i=s.index('def np_eval(')
    pre,s=s[:i],s[i:]
    pre=pre.replace('1024','2048').replace('512','1024')
    s=patch(s,'        assert hid in (512,1024)','        out[i:i + 1024]',"""        assert hid in (1024,2048) and len(w2)==8*(hid+1)
        h=hid//2
        off=bkt[:,None]*(hid+1)
        ar=np.arange(h)[None]
        tot=w2[off[:,0]+hid]*QA*QA
        tot+=(a1[:,:h]*a1[:,h:]*w2[off+ar]).sum(1)
        tot+=(a2[:,:h]*a2[:,h:]*w2[off+h+ar]).sum(1)
""")
    return pre+s
def trainer(s):
    s=swap(s,"z['w1'].shape==(6145,1024) and z['w2'].shape==(8200,)","z['w1'].shape==(6145,2048) and z['w2'].shape==(16392,)")
    return swap(s,"[0]>2*2**30","[0]>4*2**30")
def worker(s):return swap(s,'hidden=1024','hidden=2048')
def pipeline(s):
    s=worker(s)
    s=swap(s,"{'conventional512','product1024'}","{'product1024','product2048'}")
    return swap(s,"Offline 1024","Offline 2048")
def preflight(s):
    s=swap(s,'hidden=1024','hidden=2048',3)
    s=swap(s,'4 GiB dense reference gather at width 1024','8 GiB dense reference gather at width 2048')
    return swap(s,'[(1024,net,speed)]','[(2048,net,speed)]')
def deltas(s):
    return re.sub(r'\b(1024|1025|1026|1036|1038|1040)\b',lambda m:str(int(m[0])+1024),s)
def assess(s):
    s=worker(s)
    s=swap(s,'both preselected contrasts','the preselected contrasts')
    s=patch(s,"ref=R.parent/'net4-width512/","for tag,p in arms.items():",f"""ref=R.parent/'net4-product1024/fast/run-4/epoch-4.npz'
prior=ref.parent/'verified.json'
assert t.sha(ref)=='{REF}' and t.sha(prior)=='{AUDIT}' and epochs==4
original=t.read(prior)['scores']['product1024']
assert original['sha256']==t.sha(ref)
arms={{'product1024':ref,'product2048':path}}
""")
    s=swap(s,'    parity_check=parity.measure(p)',"""    # The trial's compiled zeval is specific to 2048. Reconstruct the reference
    # independently and compare every score with the original runtime record.
    parity_check=({k:original[k] for k in ('positions','exact','sha256','mae','median_ae','mse')}
                  if tag=='product1024' else parity.measure(p))""")
    s=swap(s,'    mae=abs(y-target)',"""    if tag=='product1024':assert y.tolist()==original['per_row']
    mae=abs(y-target)""")
    return s
def seal(s):
    s=s.replace('net4-product1024-cost','net4-product2048-cost').replace('net4-width512','net4-product1024')
    s=swap(s,'04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982',REF)
    s=swap(s,'width=1024,epochs=4,products_per_side=512','width=2048,epochs=4,products_per_side=1024')
    s=swap(s,'    files=sorted(',f"""    assert sha(old/'fast/run-4/verified.json')=='{AUDIT}'
    assert max(t['peak_mib'] for t in pf['timings'])<4096
    assert all(t['width']==2048 for t in pf['timings']) and len(pf['timings'])==4
    files=sorted(""")
    return swap(s,"    freeze(ROOT,files,","    files.append('../net4-product1024/fast/run-4/verified.json')\n    freeze(ROOT,files,")
def generate():
    edits=[('fast/sparse.py',sparse),('fast/sparse.cu',cuda),('fast/worker.py',worker),
           ('nnue_common.py',model),('train_cuda.py',trainer),('pipeline.py',pipeline),
           ('preflight.py',preflight),('deltas.py',deltas),('assess.py',assess),('seal.py',seal)]
    for name,f in edits:
        s=f(source(name).read_text('utf8'))
        if name.endswith('.py'):compile(s,name,'exec')
        yield name,s
def main():
    cost=read(C/'summary.json')
    check=read(C/'sha256.json')
    assert cost['meetsCostGate'] and cost['speedPercent']>=-20 and check['summary.json']==sha(C/'summary.json')
    assert sha(S/'fast/run-4/epoch-4.npz')==REF
    src=list(generate())
    (R/'fast').mkdir(exist_ok=True)
    for name,s in src:put(name,s)
    for f in ('fast/blocks.json','fast/cache.py','sl_spec.py','audit.json','test.json','check_data.py','Pause.cmd','Resume.cmd','Status.cmd','parity.py'):
        if (R/f).exists():assert f in ('fast/blocks.json','check_data.py') and sha(R/f)==sha(source(f))
        else:shutil.copyfile(source(f),R/f)
    for f in ('product/zeval.py','product/zboard.py','oracle.py'):
        assert sha(C/f)==check[f]
        pins['../'+C.name+'/'+f]=check[f]
        shutil.copyfile(C/f,R/Path(f).name)
    put('sources.json',json.dumps(pins,indent=1))
if __name__=='__main__':main()

