"""Conditional build for Cross 1024 using the sealed T20 program and unchanged cached inputs."""
from pathlib import Path
import hashlib,json,re,shutil
R=Path(__file__).resolve().parent
S=R.parent/'net4-product1024'
C=R.parent/'net4-product1024-cross-cost'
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
    for a in ('v.shape==(8,1024)','out=acc.new_empty((16384,1024))','tmp=acc.new_empty((512,8,1024))'):
        s=swap(s,a,a.replace('1024','2048'))
    return s
def cuda(s):
    return patch(s,'// One column','extern "C" __global__ void read_four',(R/'head.cu.inc').read_text('utf8'))
def model(s):
    s=swap(s,'self.w2 = nn.Parameter(torch.randn(OB, 1024) * 0.02 * (256 / 512) ** 0.5)',"""initial = (torch.randn(OB, 1024) * 0.02 * (256 / 512) ** 0.5).reshape(OB,2,512)
        self.w2 = nn.Parameter(torch.cat((initial, torch.zeros_like(initial)), 2).reshape(OB,2048))""")
    s=patch(s,'        a = left * right','        out = (x * w2',"""        same = left * right
        cross = left * torch.cat([right[B:], right[:B]], 0)
        x = torch.cat([same[:B], cross[:B], same[B:], cross[B:]], 1)
""")
    s=patch(s,"    c.update(name='sage-k8-product1024'",'    return c',"""    c.update(name='sage-k8-cross1024', terms_per_side=1024,
             activation='a,c are clipped halves of stm, b,d of other, products [ac,ad,bd,bc]',
             output='B_stm + 400 * (dot(products,head[bucket])+bias[bucket])')
""")
    s=patch(s,'    w2 = np.zeros(OB','    meta = {',"""    assert sd['w2'].shape==(OB,2048)
    w2 = np.empty((OB,2049), np.int16)
    w2[:,:2048] = np.clip(np.rint(sd['w2'] * QB), -32767, 32767)
    w2[:,2048] = np.clip(np.rint(sd['b2'] * QB), -32767, 32767)
    w2 = w2.reshape(-1)
""")
    return patch(s,'        assert hid in (512,1024)','        out[i:i + 1024]',"""        assert hid==1024 and len(w2) in (8200,16392)
        pairs=((a1,a1),(a1,a2),(a2,a2),(a2,a1)) if len(w2)==16392 else ((a1,a1),(a2,a2))
        n=512*len(pairs)
        off=bkt[:,None]*(n+1)
        ar=np.arange(512)[None]
        tot=w2[off[:,0]+n]*QA*QA
        for j,(x,y) in enumerate(pairs):
            tot+=(x[:,:512]*y[:,512:]*w2[off+j*512+ar]).sum(1)
""")
def trainer(s):
    s=swap(s,"z['w2'].shape==(8200,)","z['w2'].shape==(16392,)")
    return swap(s,"initialization='random'","initialization='same seed, zero new cross terms'")
def pipeline(s):
    s=swap(s,"{'conventional512','product1024'}","{'product1024','cross1024'}")
    s=swap(s,'Offline 1024 paired activation','Offline 1024 cross activation')
    # A venv launcher is sometimes the supervisor's parent. Verify identity using
    # an inherited, single-use nonce instead of assuming Windows PID equality.
    s=swap(s,'updated=time.time(),supervisor=os.getpid(),','updated=time.time(),supervisor=os.getpid(),launch=os.getenv("SAGE_RUN_ID"),')
    s=swap(s,"        with (ROOT/'pipeline.log')","        launch=os.urandom(16).hex()\n        with (ROOT/'pipeline.log')")
    s=swap(s,"'_worker',args[0]],cwd=ROOT,","'_worker',args[0]],cwd=ROOT,env=dict(os.environ,SAGE_RUN_ID=launch),")
    s=swap(s,"print('Supervisor PID',p.pid)","print('Launcher PID',p.pid)")
    return swap(s,"read(STATE)['supervisor']==p.pid","read(STATE).get('launch')==launch")
def preflight(s):
    s=swap(s,'    plain.load_state_dict(net.state_dict())\n','')
    s=swap(s,"    x=w.read_group","""    # The trial starts at exactly the same distribution and actual draws
    # as Product 1024. Verify parameter identity and zeroed cross terms.
    assert torch.count_nonzero(net.w2.view(8,2,1024)[:,:,512:]).item()==0
    gen=torch.Generator(device='cpu').manual_seed(t.SEED)
    assert torch.equal(net.w1.cpu(),torch.randn((6144,1024),generator=gen)*0.03)
    expect=torch.randn((8,1024),generator=gen)*0.02*(256/512)**0.5
    assert torch.equal(net.w2.view(8,2,1024)[:,:,:512].reshape(8,1024).cpu(),expect)
    assert not net.b1.count_nonzero().item() and not net.b2.count_nonzero().item()
    info['reference_init_loss']=0.007077254820615053
    assert abs(info['scratch_init_loss']-info['reference_init_loss'])<1e-8
    # Exercise the backward contribution from both views before training.
    with torch.no_grad():
        net.w2.view(8,2,1024)[:,:,512:].copy_(torch.randn((8,2,512),generator=gen)*0.035)
    info['fixture']='nonzero cross coefficients, preflight only'
    plain.load_state_dict(net.state_dict())
    x=w.read_group""")
    return swap(s,'            assert max(grad)<5e-6,grad',"""            assert max(grad)<5e-6,grad
            assert (net.w2.grad.view(8,2,1024)[:,:,512:].abs().sum(2)>0).all()""")
def assess(s):
    s=swap(s,'both preselected contrasts','the preselected contrasts')
    s=patch(s,"ref=R.parent/'net4-width512/","for tag,p in arms.items():",f"""ref=R.parent/'net4-product1024/fast/run-4/epoch-4.npz'
prior=ref.parent/'verified.json'
assert t.sha(ref)=='{REF}' and t.sha(prior)=='{AUDIT}' and epochs==4
original=t.read(prior)['scores']['product1024']
assert original['sha256']==t.sha(ref)
arms={{'product1024':ref,'cross1024':path}}
""")
    s=swap(s,'    parity_check=parity.measure(p)',"""    # The trial's compiled zeval is specific to Cross 1024. Reconstruct the reference
    # independently and compare every score with the original runtime record.
    parity_check=({k:original[k] for k in ('positions','exact','sha256','mae','median_ae','mse')}
                  if tag=='product1024' else parity.measure(p))""")
    s=swap(s,'    mae=abs(y-target)',"""    if tag=='product1024':assert y.tolist()==original['per_row']
    mae=abs(y-target)""")
    return s
def seal(s):
    s=s.replace('net4-product1024-cost','net4-product1024-cross-cost').replace('net4-width512','net4-product1024')
    s=swap(s,'04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982',REF)
    s=swap(s,'width=1024,epochs=4,products_per_side=512','width=1024,epochs=4,products_per_side=1024')
    s=swap(s,'    files=sorted(',f"""    assert sha(old/'fast/run-4/verified.json')=='{AUDIT}'
    assert max(t['peak_mib'] for t in pf['timings'])<4096
    assert all(t['width']==1024 for t in pf['timings']) and len(pf['timings'])==4
    files=sorted(""")
    return swap(s,"    freeze(ROOT,files,","    files.append('../net4-product1024/fast/run-4/verified.json')\n    freeze(ROOT,files,")
def generate():
    edits=[('fast/sparse.py',sparse),('fast/sparse.cu',cuda),
           ('nnue_common.py',model),('train_cuda.py',trainer),('pipeline.py',pipeline),
           ('preflight.py',preflight),('assess.py',assess),('seal.py',seal)]
    for name,f in edits:
        s=f(source(name).read_text('utf8'))
        if name.endswith('.py'):compile(s,name,'exec')
        yield name,s
def main():
    cost=read(C/'summary.json')
    check=read(C/'sha256.json')
    assert sha(C/'sha256.json')=='b329e5cec37726d0ca7a9f61076d23eacd029077bdcc97cdcfea1b0106333ba7'
    assert cost['meetsCostGate'] and cost['speedPercent']>=-5 and check['summary.json']==sha(C/'summary.json')
    assert sha(S/'fast/run-4/epoch-4.npz')==REF
    src=list(generate())
    (R/'fast').mkdir(exist_ok=True)
    for name,s in src:put(name,s)
    for f in ('fast/blocks.json','fast/cache.py','sl_spec.py','audit.json','test.json','check_data.py','Pause.cmd','Resume.cmd','Status.cmd','parity.py','fast/worker.py','deltas.py'):
        if (R/f).exists():assert f in ('fast/blocks.json','check_data.py') and sha(R/f)==sha(source(f))
        else:shutil.copyfile(source(f),R/f)
    for f in ('product/zeval.py','product/zboard.py','oracle.py'):
        assert sha(C/f)==check[f]
        pins['../'+C.name+'/'+f]=check[f]
        shutil.copyfile(C/f,R/Path(f).name)
    put('sources.json',json.dumps(pins,indent=1))
if __name__=='__main__':main()

