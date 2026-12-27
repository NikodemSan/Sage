"""Retrospective replay of public model comparisons. No new searches or candidate reads."""
from pathlib import Path
import sys,os,hashlib,io,json,csv
R=Path(__file__).resolve().parent
D=R.parent
SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
C=D/'net4-product-dense'
P=D/'net4-product-pressure'
assert __debug__ and SHA(C/'resource_lane.py')=='ffac39669e17b401e86031655a956ccdd0af10249460c0cfaea41f4eaf028714'
sys.path.insert(0,str(C))
from resource_lane import pin
lane=pin(8)
assert SHA(P/'features.py')=='d224f0c9380fe95de8f1bf6e9cb2e63b5e1df796686d17937a14b96e668ec4dd'
assert SHA(P/'panels.py')=='ff4f5c3cb90139507210dde78ec76dbbd87f4434452bea786e467efcee59c523'
sys.path.insert(0,str(P))
import panels as p
from panels import q,hold
import numpy as np,numba,chess

def put(n,b):
    out=R/n
    if not out.exists():
        with out.open('xb') as f:f.write(b)
    assert out.read_bytes()==b
    return SHA(out)

def dump(n,x):
    return put(n,(json.dumps(x,indent=1,sort_keys=True,allow_nan=False)+'\n').encode())

@numba.njit
def cross(rows,w,head,mg,eg,phases,values):
    # The Cross layout has a within-side and opposite-side product per left factor.
    res=np.zeros(len(rows),np.int32)
    for i in range(len(rows)):
        a=rows[i]
        turn=a[35]
        mm=0;ee=0;cnt=0;mat=0;phase=0
        act=np.empty((2,1024),np.int64)
        for side in (0,1):
            rev=side^turn
            sq=((a[34]>>8)^56) if rev else (a[34]&255)
            offset=(2*(sq//16)+((sq&7)//4))*768
            act[side]=w[-1]
            for j in range(32):
                f=int(a[j])
                if f==768:break
                if side==0:
                    mm+=mg[f];ee+=eg[f];mat+=values[f//64];phase+=phases[f//64];cnt+=1
                idx=offset+((((f+384)%768)^56) if rev else f)
                for k in range(1024):
                    act[side,k]+=w[idx,k]
        for side in (0,1):
            for k in range(1024):
                act[side,k]=min(255,max(0,act[side,k]))
        phase=min(phase,24)
        psq=(mm*phase+ee*(24-phase))//24
        h=head[min(7,(cnt-2)//4)]
        total=h[2048]*255*255
        for side in (0,1):
            for k in range(512):
                i1=side*1024+k
                total+=act[side,k]*(h[i1]*act[side,512+k]+h[i1+512]*act[1-side,512+k])
        score=((psq if not turn else -psq)+total*400//(255*255*4096))*(208+mat//120)//256
        res[i]=max(-20000,min(20000,score-score*a[33]//212))
    return res

def main():
    for src in [C/'resource_lane.py',P/'features.py',P/'panels.py',q.R/'quality.py']:hold(src)
    src,prev,counts=q.inputs()
    live=p.games()
    colours=p.verify_played(live)
    panels=list(p.panels(dict(labels=prev,games=live,pc=counts)))
    rows=np.ascontiguousarray(np.concatenate([src,live['rows'].reshape(-1,36)]))
    digest=hashlib.sha256(rows).hexdigest()
    assert digest=='b15ccb5f88c339d3d7ef6cf344a2a83e7ff20dd779ad69a0d711e0b8426a5830'
    legacy=D/'net4-product-review12'
    proof=read(hold(legacy/'earlier.json','ce5f0b5f0063a36aea456920a04e0eebf0dc6509b7697d6b5552581bee7a1a68'))
    with np.load(hold(legacy/'earlier.npz',proof['predictions']),allow_pickle=False) as z:known=dict(z)
    tests=read(q.D/'net4-width512/test.json')
    base=D/'net4-data-rebuild'
    old=read(hold(base/'assessment/static.json','0cddd4e073831e686d13d91667f8913cb12cc5dada8576e4add86703e3c384da'))
    net4=D/'sage-public-research/sage_epyc/weights.npz'
    lib={'net4':hold(net4,old['scores'][0]['sha256'])}
    known['net4']=np.array(old['per_row']['weights.npz'])
    for name,rel in [('epoch4','net4-data-rebuild/fast/run'),('scaled','net4-scale812/fast/run-4'),
                     ('wide','net4-width512/fast/run-4'),('product','net4-product1024/fast/run-4'),
                     ('double','net4-product2048/fast/run-4')]:
        path=rel+'/epoch-4.npz'
        lib[name]=hold(D/path,proof['files'][path])
    folder=D/'net4-product1024-cross/fast/run-4'
    h=read(hold(folder/'verified.json','c179fd7661ff3b4a4a127274514cf4d83b95184717174f8af5b05362a6d7b229'))['scores']['cross1024']
    known['cross']=np.array(h['per_row'])
    lib['cross']=hold(folder/'epoch-4.npz',h['sha256'])
    folder=D/'net4-product-shared'
    with hold(folder/'predictions.csv','71f8fdb50201884083106548a24b045f04755a8a6104a5ce202be7aa4038225c').open() as f:
        known['shared']=np.array([int(r['shared']) for r in csv.DictReader(f) if r['source']=='legacy'])
    lib['shared']=hold(folder/'fit/epoch-4.npz','325fcfc23f6711b0d89e51329380ba6c7c9370e8e87751c9a046a7da09f610d3')
    assert len(lib)==len(known)==8 and SHA(lib['product'])==p.NETWORK
    phase=np.array([0,1,1,2,4,0]*2)
    material=np.array([100,320,330,500,900,0]*2)
    predictions={}
    for n,path in lib.items():
        with np.load(path,allow_pickle=False) as z:
            assert z['w1'].shape[0]==6145 and np.array_equal(z['w1'][-1],z['b1'])
            args=(rows,z['w1'],z['w2'].reshape(8,-1).astype(np.int64),z['mg'],z['eg'],phase,material)
            mode=int(n in ('product','double','shared'))
            if n=='cross':assert args[2].shape==(8,2049)
            else:assert args[2].shape[1]==(2-mode)*args[1].shape[1]+1
            # Exclude int16 overflow as a source of arithmetic disagreement.
            assert abs(z['w1'].astype(np.int32)).max()*33<32768
            y=cross(*args) if n=='cross' else q.compute(*args,mode)
        assert len(y)==218271 and len(known[n]) in (837,len(src))
        assert np.array_equal(y[:len(known[n])],known[n]),n
        if n=='product':assert np.array_equal(y[len(src):].reshape(-1,2),live['first_parent'])
        predictions[n]=y.astype(np.int16)
        print(n,len(y),len(known[n]),flush=True)
    arrays=dict(scores=np.stack(list(predictions.values())),protected_cp=np.array([t['cp'] for t in tests]),
                protected_pieces=(rows[:837,:32]!=768).sum(1),decision_ids=live['id'])
    for key,pool,mask,gap,groups,pc in panels:
        starts=np.arange(837,len(src),2) if pool=='ev' else np.arange(len(src),len(rows),2)
        if pool=='played':
            assert np.array_equal(gap,-live['prices'][mask,int(key=='quiet_deep')])
        arrays[key]=np.column_stack([starts[mask],gap,groups,pc]).astype(np.int32)
        assert np.array_equal(arrays[key][:,1],gap)
    binary=io.BytesIO()
    np.savez_compressed(binary,**arrays)
    pack=put('panels.npz',binary.getvalue())
    dump('sources.json',dict(code=SHA(R/'review.py'),inputs=q.pins,lane=lane,versions=[sys.version.split()[0],
         np.__version__,numba.__version__,chess.__version__],nets={n:SHA(f) for n,f in lib.items()},
         order=list(lib),known={n:len(v) for n,v in known.items()},colours=colours,rows=digest,outputs=pack))

if __name__=='__main__':main()
