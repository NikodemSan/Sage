"""Assemble the matched grouped readout experiment from local sealed inputs."""
from pathlib import Path
import hashlib,json,shutil
R=Path(__file__).resolve().parent
S=R.parent/'net4-product1024'
C=R.parent/'net4-product1024-group-slice'
X=R.parent/'net4-product1024-cross'
REF='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
VERIFY='283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert __debug__
assert sha(S/'ready.json')=='d2e50a8d8bb80e8872222d0640cad9b9f37dd8c33f2d444d0e54f841cb014f08'
assert sha(S/'fast/ready.json')=='0cf10700f26691d2b4cf16ab58cf0960f0bec542810cd9f0da9712e712a0d579'
assert sha(S/'fast/run-4/verified.json')==VERIFY and sha(S/'fast/run-4/epoch-4.npz')==REF
assert sha(X/'ready.json')=='f3522a49dc47bcdaebea8c4ad4b79f99c314003b729bd2b90795808a27e8c81a'
assert sha(C/'sha256.json')=='e9e5134e8c5a59f54ec4bd892b2d4964c0c9ebea8d321d1b5ef5197a1c30c63f'
pins={}
def source(rel,base=S):
    p=base/rel
    assert sha(p)==read(p.parent/'ready.json')['files'][p.name],rel
    pins[base.name+'/'+rel]=sha(p)
    return p
def put(f,s):
    if f.endswith('.py'):compile(s,f,'exec')
    with (R/f).open('x',encoding='utf8',newline='\n') as fp:fp.write(s)
def swap(s,a,b,n=1):
    assert s.count(a)==n,(a,s.count(a))
    return s.replace(a,b)
def patch(s,a,b,repl):
    i=s.index(a)
    j=s.index(b,i+len(a))
    return s[:i]+repl+s[j:]
def sparse(s):
    s=swap(s,'Head.apply(acc,b,v,bucket)','Head.apply(acc,b,v,bucket,self.qat)')
    return patch(s,'class Head(torch.autograd.Function):','class FastInputs:',"""class Head(torch.autograd.Function):
    @staticmethod
    def forward(ctx,acc,bias,v,bk,qat):
        assert acc.shape==(32768,1024) and bias.shape==(1024,) and v.shape==(8,2080) and bk.shape==(16384,)
        assert all(p.is_contiguous() and p.device==acc.device and p.dtype==torch.float32 for p in (acc,bias,v))
        assert bk.dtype==torch.long and bk.device==acc.device and bk.is_contiguous()
        out=acc.new_empty((16384,1024))
        act=acc.new_empty((16384,16))
        live=torch.empty_like(act)
        extra=torch.empty_like(act)
        kernels()('quant_head' if qat else 'head',16384,512,acc,bias,v,bk,out,extra,act,live)
        ctx.save_for_backward(acc,bias,v,bk,act,live)
        return out.sum(1)+extra.sum(1)
    @staticmethod
    def backward(ctx,g):
        acc,bias,v,bk,act,live=ctx.saved_tensors
        q=torch.empty_like(acc)
        tmp=acc.new_empty((512,8,2080))
        dg=torch.empty_like(act)
        g=g.contiguous()
        kernels()('gate_grad',512,32,v,bk,g,act,live,dg,tmp)
        kernels()('reverse_head',1024,512,acc,bias,v,bk,g,dg,q,tmp)
        return q,q.sum(0),tmp.sum(0),None,None

""")
def cuda(s):
    return patch(s,'// One column','extern "C" __global__ void read_four',(R/'head.cu.inc').read_text('utf8'))
def model(s):
    s=swap(s,'self.w2 = nn.Parameter(torch.randn(OB, 1024) * 0.02 * (256 / 512) ** 0.5)',"""initial = torch.randn(OB,1024)*0.02*(256/512)**0.5
        projection = torch.randn(OB,1024)*0.125
        self.w2 = nn.Parameter(torch.cat((initial, projection, torch.full((OB,16),0.25), torch.zeros(OB,16)),1))""")
    s=swap(s,'        out = (x * w2[bucket]).sum(1) + b2[bucket]',"""        v = w2[bucket]
        direct = (x*v[:,:1024]).sum(1)
        z = (x*v[:,1024:2048]).reshape(B,2,16,32)
        z = z[:,0]+z[:,1]
        # Match the FP32 tree of the warp reductions using dense tensor operations.
        for stride in (16,8,4,2,1):
            z=z[:,:,:stride]+z[:,:,stride:]
        u=(z.squeeze(-1)+v[:,2048:2064]).clamp(0,1)
        if self.qat:
            discrete=torch.floor(u*255.+.5)*(1./255.)
            u=discrete.detach()+(u-u.detach())
        extra=(u.square()*v[:,2064:2080]).sum(1)
        out = direct+extra+b2[bucket]""")
    s=patch(s,"    c.update(name='sage-k8-product1024'",'    return c',"""    c.update(name='sage-k8-group1024',terms_per_side=512,groups=16,group_width=32,
             activation='pairs from clipped halves, hidden clip round-half-up QA then square',
             layout='direct 1024, projection 1024, bias 16, coefficient 16, scalar bias',
             output='B_stm + 400 * (direct + grouped + bias[bucket])')
""")
    s=patch(s,'    w2 = np.zeros(OB','    meta = {',"""    assert sd['w2'].shape==(OB,2080)
    w2=np.empty((OB,2081),np.int16)
    w2[:,:2080]=np.clip(np.rint(sd['w2']*QB),-32767,32767)
    w2[:,2080]=np.clip(np.rint(sd['b2']*QB),-32767,32767)
    w2=w2.ravel()
""")
    return patch(s,'        assert hid in (512,1024)','        out[i:i + 1024]',"""        assert hid==1024 and len(w2) in (8200,16648)
        head=w2.reshape(8,-1)[bkt]
        products=np.hstack((a1[:,:512]*a1[:,512:],a2[:,:512]*a2[:,512:]))
        tot=head[:,-1]*QA*QA+(products*head[:,:1024]).sum(1)
        if len(w2)==16648:
            z=(products*head[:,1024:2048]).reshape(-1,2,16,32).sum(axis=(1,3))
            z+=head[:,2048:2064]*QA*QA
            h=np.clip((z+QA*QB//2)//(QA*QB),0,QA)
            tot+=(h*h*head[:,2064:2080]).sum(1)
""")
def trainer(s):
    s=swap(s,"z['w2'].shape==(8200,)","z['w2'].shape==(16648,)")
    return swap(s,"initialization='random'","initialization='same seed, new group projections, zero hidden output'")
def preflight(s):
    s=swap(s,'    plain.load_state_dict(net.state_dict())\n','')
    s=swap(s,'    x=w.read_group',"""    gen=torch.Generator(device='cpu').manual_seed(t.SEED)
    assert torch.equal(net.w1.cpu(),torch.randn((6144,1024),generator=gen)*0.03)
    expect=torch.randn((8,1024),generator=gen)*0.02*(256/512)**0.5
    assert torch.equal(net.w2[:,:1024].cpu(),expect)
    assert torch.equal(net.w2[:,1024:2048].cpu(),torch.randn((8,1024),generator=gen)*0.125)
    assert torch.all(net.w2[:,2048:2064]==0.25)
    assert not torch.count_nonzero(net.w2[:,2064:]).item()
    assert not net.b1.count_nonzero().item() and not net.b2.count_nonzero().item()
    info['reference_init_loss']=0.007077254820615053
    assert abs(info['scratch_init_loss']-info['reference_init_loss'])<1e-8
    # Exercise positive and saturated group units and both views in the fixture.
    with torch.no_grad():
        net.w2[:,2064:].copy_(torch.randn((8,16),generator=gen)*0.09)
        net.w2[:,2048]=-0.5
        net.w2[:,2049]=1.5
    info['fixture']='nonzero output coefficients and two saturation paths, preflight only'
    plain.load_state_dict(net.state_dict())
    x=w.read_group""")
    return swap(s,'            assert max(grad)<5e-6,grad',"""            sections=[]
            for a,b in [(0,1024),(1024,2048),(2048,2064),(2064,2080)]:
                f1=net.w2.grad[:,a:b]
                f2=plain.w2.grad[:,a:b]
                assert (f1.abs().sum(1)>0).all()
                sections.append(float((f1-f2).norm()/f2.norm().clamp_min(1e-18)))
            grad.extend(sections)
            assert max(grad)<5e-6,grad""")
def tags(s):return s.replace('cross1024','group1024').replace('Cross 1024','Group 1024').replace('1024 cross activation','1024 grouped activation')
def seal(s):
    s=swap(s,'net4-product1024-cross-cost','net4-product1024-group-slice',2)
    return swap(s,'products_per_side=1024','products_per_side=512,groups=16,group_width=32')
def generate():
    for name,f in [('fast/sparse.py',sparse),('fast/sparse.cu',cuda),('nnue_common.py',model),
                   ('train_cuda.py',trainer),('pipeline.py',tags),('preflight.py',preflight),('assess.py',tags),('seal.py',seal)]:
        s=f(source(name,X if name in ('pipeline.py','assess.py','seal.py') else S).read_text('utf8'))
        if name.endswith('.py'):compile(s,name,'exec')
        yield name,s
def main():
    cost=read(C/'summary.json')
    check=read(C/'sha256.json')
    assert cost['meetsCostGate'] and cost['speedPercent']>=-7.5 and check['summary.json']==sha(C/'summary.json')
    src=list(generate())
    (R/'fast').mkdir(exist_ok=True)
    for name,s in src:put(name,s)
    for f in ('fast/blocks.json','fast/cache.py','sl_spec.py','audit.json','test.json','check_data.py','Pause.cmd','Resume.cmd','Status.cmd','parity.py','fast/worker.py','deltas.py'):
        if (R/f).exists():assert f in ('fast/blocks.json','check_data.py') and sha(R/f)==sha(source(f))
        else:shutil.copyfile(source(f),R/f)
    for f in ('product/zeval.py','product/zboard.py','oracle.py'):
        assert sha(C/f)==check[f]
        pins[C.name+'/'+f]=check[f]
        shutil.copyfile(C/f,R/Path(f).name)
    put('sources.json',json.dumps(pins,indent=1))
if __name__=='__main__':main()
