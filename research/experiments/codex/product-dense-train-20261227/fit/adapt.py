"""Build the isolated experiment from the archived trainer and cost-tested player."""
from pathlib import Path
import hashlib,json

R=Path(__file__).resolve().parent
B=R.parent/'net4-product1024'
T=R.parent/'net4-product-dense'
BASE='d2e50a8d8bb80e8872222d0640cad9b9f37dd8c33f2d444d0e54f841cb014f08'
FAST='0cf10700f26691d2b4cf16ab58cf0960f0bec542810cd9f0da9712e712a0d579'
NETWORK='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
COST='a46ecda2bc4eaa23ff65694b5ed8b8d2f81c05c94a4988001dbe6f2a86fbf58b'
RUNTIME='0598b1bf060433b259a10dededa70f63530eaec1548f0a56fef432de4ec584b7'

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

def worker(s):
    return once(s,'sys.path.insert(0,str(H.parent))',
                'sys.path.insert(0,str(H))\n'+'sys.path.insert(0,str(H.parent))')

def cuda(s):
    # Emit both entry points to avoid testing a per-channel flag.
    start=s.index('extern "C" __global__ void head(')
    stop=s.index('extern "C" __global__ void reverse_head(')
    first=once(s[start:stop],'float* products)','float* products,float* features)')
    variants=[]
    for name,feat in [('head','a*b'),('qat_head','float((__float2int_rn(a*255.f)*__float2int_rn(b*255.f))>>9)')]:
        t=once(first,'void head(','void '+name+'(')
        variants.append(once(t,'    products[i*1024+c]=','    features[i*1024+c]='+feat+';\n    products[i*1024+c]='))
    reverse=once(s[stop:],'const float* grad,float* grad_acc','const float* grad,const float* extra,float* grad_acc')
    reverse=once(reverse,'gw=g*weights[h*1024+c];','gw=g*weights[h*1024+c]+extra[i*1024+c];')
    return s[:start]+''.join(variants)+reverse

def sparse(s):
    s=once(s,'return baseline+CP_SCALE*(Head.apply(acc,b,v,bucket)+h[bucket])',
'''from dense_train import accelerated
            direct,x=Head.apply(acc,b,v,bucket,self.qat)
            return baseline+CP_SCALE*(direct+h[bucket]+accelerated(self,x,bucket))''')
    s=once(s,'def forward(ctx,acc,bias,v,bk):','def forward(ctx,acc,bias,v,bk,qat):')
    s=once(s,"kernels()('head',32768,512,acc,bias,v,bk,out)",'''features=torch.empty_like(out)
        ctx.qat=qat
        kernels()('qat_head' if qat else 'head',32768,512,acc,bias,v,bk,out,features)''')
    s=once(s,'return out.sum(1)','return out.sum(1),features')
    s=once(s,'def backward(ctx,g):','def backward(ctx,g,extra):')
    s=once(s,"kernels()('reverse_head',1024,512,acc,bias,v,bk,g.contiguous(),q,tmp)",
'''if ctx.qat:extra=extra*127.5
        kernels()('reverse_head',1024,512,acc,bias,v,bk,g.contiguous(),extra.contiguous(),q,tmp)''')
    return once(s,'return q,q.sum(0),tmp.sum(0),None','return q,q.sum(0),tmp.sum(0),None,None')

def common(s):
    s=once(s,'self.qat = False','self.qat = False\n        import dense_train\n        dense_train.initialise(self)')
    i=s.index('        left, right = acc.clamp')
    j=s.index('        return base + CP_SCALE * out',i)
    s=s[:i]+'''        import dense_train
        x,correction=dense_train.reference(self,acc,bucket)
        out=(x*w2[bucket]).sum(1)+b2[bucket]+correction
'''+s[j:]
    s=once(s,'self.w1.clamp_(-3.0, 3.0)','import dense_train\n        dense_train.constrain(self)\n        self.w1.clamp_(-3.0, 3.0)')
    s=once(s,'    return c\n\n\ndef export_npz',"""    c.update(name='sage-k8-product1024-dense8',projection_width=8,
        quantization='X=floor(product/512), W=256, bias=32640, h=clip(floor((XW+bias+64)/128),0,255), final=4096',
        output='direct paired products plus h squared times output weights before original floor')
    return c


def export_npz""")
    s=once(s,'    np.savez(path, w1=w1,',"""    projection=np.rint(sd['projection']*256)
    offset=np.rint(sd['offset']*32640)
    final=np.rint(sd['final']*4096)
    assert abs(projection).max()<=127 and abs(offset).max()<=65280 and abs(final).max()<32768
    np.savez(path, projection=projection.astype(np.int8),offset=offset.astype(np.int32),
             final=final.astype(np.int16),w1=w1,""")
    return once(s,'        out[i:i + 1024] = base + (tot * CP_SCALE)',"""        if 'projection' in wz:
            pairs=np.concatenate((prod(a1),prod(a2)),axis=1)
            for bucket in range(8):
                ix=(bkt==bucket)
                z=(pairs[ix]//512) @ wz['projection'][bucket].astype(np.int64).T+wz['offset'][bucket]
                h=np.clip((z+64)//128,0,255)
                tot[ix]+=h**2 @ wz['final'][bucket].astype(np.int64)
        out[i:i + 1024] = base + (tot * CP_SCALE)""")

def parity(s):
    return once(once(s,"z['w2']=np.ascontiguousarray(z['w2'],dtype=np.float64)",
"""p=z.get('projection',np.zeros((8,8,1024),np.int8))
    f=z.get('final',np.zeros((8,8),np.int16))
    o=z.get('offset',np.zeros((8,8),np.int32))
    packed=ze.pack(z['w1'],z['w2'],p,o,f)"""),"acc,0,z['w1'],z['w2'],np.int32","acc,0,z['w1'],packed,np.int32")

def oracle(s):
    s=once(s,'readout=e.w2.reshape','readout=e.raw.reshape')
    s=once(s,'norm=acc[ply,:,:1024].astype(np.int64)','norm=acc[ply].view(np.int16)[:,:1024].astype(np.int64)')
    s=once(s,'head=readout[min(7,(len(ids)-2)//4)]','bucket=min(7,(len(ids)-2)//4)\n        head=readout[bucket]')
    return once(s,'            g=(linear+total*400',"""            x=np.concatenate((a*c,d*f))
            u=e.projection[bucket] @ (x//512)+e.offset[bucket]
            units=np.clip((u+64)//128,0,255)
            total+=int(e.final[bucket]@(units*units))
            g=(linear+total*400""")

def deltas(s):
    s=once(s,"w2=np.ascontiguousarray(z['w2'],np.float64)","""raw=z['w2'],projection=z['projection'],offset=z['offset'],final=z['final'],
    w2=ze.pack(w1,z['w2'],z['projection'],z['offset'],z['final'])""")
    return s

def assess(s):
    s=once(s,"len(ck['optimizer']['state'])==4","len(ck['optimizer']['state'])==7")
    s=once(s,"['w1','w2','b1','b2','mg','eg']","['w1','w2','b1','b2','mg','eg','projection','offset','final']")
    i=s.index("ref=R.parent/")
    j=s.index('for tag,p in arms.items():',i)
    s=s[:i]+f"""ref=R.parent/'net4-product1024/fast/run-4/epoch-4.npz'
assert t.sha(ref)=='{NETWORK}'
assert epochs==4
arms={{'product1024':ref,'dense8':path}}
"""+s[j:]
    s=once(s,"    prev[tag]=(mae,sq)","""    if tag=='product1024':
        old=t.read(ref.parent/'verified.json')['scores']['product1024']
        assert y.tolist()==old['per_row']
    prev[tag]=(mae,sq)""")
    return s

def pipeline(s):
    return once(s,"{'conventional512','product1024'}","{'product1024','dense8'}")

def main():
    assert __debug__ and sha(B/'ready.json')==BASE and sha(B/'fast/ready.json')==FAST
    assert sha(B/'fast/run-4/epoch-4.npz')==NETWORK
    assert sha(T/'inputs.json')==RUNTIME and sha(T/'assessment.json')==COST and read(T/'assessment.json')['passed']
    inputs=read(B/'ready.json')['files']
    inputs.update({'fast/'+k:v for k,v in read(B/'fast/ready.json')['files'].items()})
    copy=['fast/blocks.json','fast/cache.py','train_cuda.py','sl_spec.py',
          'check_data.py','audit.json','test.json','zboard.py']
    changes={'fast/worker.py':worker,'fast/sparse.py':sparse,'fast/sparse.cu':cuda,'nnue_common.py':common,
             'parity.py':parity,'assess.py':assess,'oracle.py':oracle,'deltas.py':deltas,'pipeline.py':pipeline}
    for n in copy+list(changes):
        assert sha(B/n)==inputs[n],n
        put(n,changes[n]((B/n).read_text(encoding='utf8')) if n in changes else (B/n).read_bytes())
    engine=read(T/'inputs.json')['engines']['dense']
    for n in ['zeval.py','zpaired.py','zdense.py','sl_spec.py','zboard.py']:
        p=T/'dense'/n
        assert sha(p)==engine[n]
        put(n,p.read_bytes())
    put('sources.json',json.dumps(dict(trainer=BASE,fast=FAST,network=NETWORK,cost=COST,runtime=RUNTIME,
            inherited={n:inputs[n] for n in copy+list(changes)},deployment=engine),sort_keys=True,indent=2)+'\n')
    print('Materialized dense training and deployment sources.')

if __name__=='__main__':main()
