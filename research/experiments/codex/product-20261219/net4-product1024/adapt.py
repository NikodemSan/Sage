"""Rebuild on sealed conventional-512 inputs. No changes to those inputs."""
import json,hashlib,shutil
from pathlib import Path
R=Path(__file__).resolve().parent
C=R.parent/'net4-product1024-cost'
S=R.parent/'net4-width512'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda p:json.loads(p.read_bytes())
pins={}
def read(rel):
    p=S/rel
    q=(S/'fast' if rel.startswith('fast/') else S)/'ready.json'
    assert load(q)['files'][p.name]==sha(p),p.name
    pins[rel]=sha(p)
    return p
def write(rel,x):
    if rel.endswith('.py'):compile(x,rel,'exec')
    with (R/rel).open('x',encoding='utf8',newline='\n') as f:f.write(x)
def replace(s,a,b,n=1):
    assert s.count(a)==n,(a,s.count(a))
    return s.replace(a,b)
def between(s,a,b,t):
    k=s.index(a)
    return s[:k]+t+s[s.index(b,k+len(a)):]
def sparse(s):
    for a,b,n in [('#define WIDTH 512','#define WIDTH 1024',1),('(6144,512)','(6144,1024)',2),('(32768,512)','(32768,1024)',2),('bias.shape==(512,)','bias.shape==(1024,)',1),("'read_four',16384,256","'read_four',16384,512",1),("'add_rows',32768,512","'add_rows',32768,1024",1)]:
        s=replace(s,a,b,n)
    s=between(s,"            if method=='bag':","    return Net","""            assert method=='fused'
            acc=Sparse.apply(idx,w)
            from nnue_common import CP_SCALE
            return baseline+CP_SCALE*(Head.apply(acc,b,v,bucket)+h[bucket])
""")
    return s
def cuda(s):
    return between(s,'extern "C" __global__ void head(', 'extern "C" __global__ void read_four(', (R/'head.cu.inc').read_text()+'\n')
def model(s):
    s=replace(s,"6144 inputs, 256 hidden","6144 inputs, 1024 channels in 512 pairs")
    s=replace(s,"SCReLU -> 8 output heads","clipped products -> 8 output heads")
    s=replace(s,"def __init__(self, kb=8, hidden=256):","def __init__(self, kb=8, hidden=1024):\n        assert kb==8 and hidden==1024")
    s=replace(s,'torch.randn(OB, 2 * hidden) * 0.02 * (256 / hidden)', 'torch.randn(OB, 1024) * 0.02 * (256 / 512)')
    s=replace(s,'a = acc.clamp(0, 1).square()','left, right = acc.clamp(0, 1).chunk(2,dim=1)\n        a = left * right')
    s=replace(s,'[B,2H]','[B,H]')
    s=between(s,'def load_npz_into(', 'def np_to_t(', '')
    s=replace(s,"    return c\n\n\ndef export_npz", """    assert hidden==1024 and kb==8
    c.update(name='sage-k8-product1024',terms_per_side=512,activation='clip(x[k],0,1)*clip(x[k+512],0,1)',
             output='B_stm + 400 * (dot(concat(products_stm,products_other), head[bucket])+bias[bucket])')
    return c


def export_npz""")
    s=s.replace('2 * hid','hid')
    s=replace(s,'<=30 features','<=32 features').replace('[:, -30:]','[:, -32:]')
    s=between(s,'        off = bkt *','        out[i:i + 1024] =',"""        assert hid in (512,1024) and len(w2)==8200
        off=bkt[:,None]*1025
        def prod(x):
            return x[:,:512]*x[:,-512:]
        ar=np.arange(512)[None]
        tot=w2[off[:,0]+1024]*QA*QA
        tot+=(prod(a1)*w2[off+ar]).sum(1)+(prod(a2)*w2[off+512+ar]).sum(1)
""")
    return s
def trainer(s):
    return replace(s,"z['w1'].shape==(6145,512)","z['w1'].shape==(6145,1024) and z['w2'].shape==(8200,)")
def wide(s):
    return replace(s,'hidden=512','hidden=1024')
def assess(s):
    s=wide(s)
    return between(s,"ref=O/'fast/run/epoch-4.npz'","for tag,p in arms.items():","""ref=R.parent/'net4-width512/fast/run-4/epoch-4.npz'
assert t.sha(ref)=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
assert epochs==4
arms={'conventional512':ref,'product1024':path}
""")
def supervisor(s):
    s=replace(wide(s),'Offline width test. Default command is status. Start only after human go-ahead.','Offline 1024 paired activation. Default command is status.')
    return replace(s,"{'epoch4','h256_812m','h512_812m'}","{'conventional512','product1024'}")
def deltas(s):
    s=replace(s,'assert w1.shape==(6145,512)','assert w1.shape==(6145,1024) and np.array_equal(w1[-1],bias)')
    for v in [528,526,524,514,513]:s=s.replace(str(v),str(v+512))
    return replace(s,'result=dict(positions=len(cases),compared=counts,weights=sha)',"""from types import SimpleNamespace
import oracle
obj=SimpleNamespace(acc=acc,w1=w1,b1=bias,w2=np.ascontiguousarray(z['w2'],np.float64),b2=np.int32(z['b2']))
direct=oracle.check(zb,ze,obj,cases,False)
assert direct['queries']==25541 and direct['changed']>10000
result=dict(positions=len(cases),compared=counts,weights=sha,direct=direct)""")
def preflight(s):
    s=between(s,"    original=t.ROOT.parent/", "    m=t.read(t.D/",'')
    s=replace(s,'hidden=512','hidden=1024',3)
    s=s.replace('2 GiB dense reference gather at width 512','4 GiB dense reference gather at width 1024')
    s=between(s,'    # Time the same','            for qat in (False,True):',"""    timings=[]
    for trial in range(2):
        for width,model,d in [(1024,net,speed)]:
""")
    return s
def main():
    assert sha(S/'ready.json')=='8d331671b52ca99aaa390ba4c69dd1f33b0bb8a6952354243f3361493154c788'
    assert sha(S/'fast/ready.json')=='ef573956f37fa3c071d1b7acf16be39cab65d5083d587ab444d2475b33cfb01e'
    (R/'fast').mkdir(exist_ok=True)
    for rel in ('fast/blocks.json','fast/cache.py','sl_spec.py','audit.json','test.json','check_data.py','Pause.cmd','Resume.cmd','Status.cmd','parity.py'):
        ref=read(rel)
        if (R/rel).exists():assert sha(R/rel)==sha(ref)
        else:shutil.copyfile(ref,R/rel)
    for rel,f in [('fast/sparse.py',sparse),('fast/sparse.cu',cuda),('fast/worker.py',wide),('nnue_common.py',model),('assess.py',assess),('train_cuda.py',trainer),('pipeline.py',supervisor),('preflight.py',preflight),('deltas.py',deltas)]:
        write(rel,f(read(rel).read_text(encoding='utf8')))
    inputs=load(C/'inputs.json')['hashes']
    for src in ['product/zboard.py','product/zeval.py','oracle.py']:
        assert inputs[src]==sha(C/src)
        shutil.copyfile(C/src,R/Path(src).name)
        pins['../'+C.name+'/'+src]=sha(C/src)
    write('sources.json',json.dumps(pins,indent=1))
if __name__=='__main__':main()
