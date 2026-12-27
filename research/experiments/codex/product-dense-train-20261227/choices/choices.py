"""Same pair panels, no parameter search. Verify sign using an explicit two-move player."""
from pathlib import Path
import json,hashlib,sys,io
R=Path(__file__).resolve().parent
D=R.parent
T=D/'net4-product-dense'
F=D/'net4-product-dense-fit'
G=D/'net4-product-pressure'
W=F/'fast/run-4'
KEY='3b4a5dae4cfdf8487b9bd8018c29c002cc9ff492b51410a8a4c90817a5270f37'
BASE='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
RUNTIME='0598b1bf060433b259a10dededa70f63530eaec1548f0a56fef432de4ec584b7'
SEED=27122601
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(n,b):
    p=R/n
    if not p.exists():
        with p.open('xb') as z:z.write(b)
    assert p.read_bytes()==b
def save(n,a):
    put(n,(json.dumps(a,sort_keys=True,indent=1,allow_nan=False)+'\n').encode())
def store(n,**kw):
    b=io.BytesIO()
    np.savez_compressed(b,**kw)
    put(n,b.getvalue())

assert __debug__ and sha(T/'inputs.json')==RUNTIME
assert sha(G/'features.py')=='d224f0c9380fe95de8f1bf6e9cb2e63b5e1df796686d17937a14b96e668ec4dd'
assert sha(G/'panels.py')=='ff4f5c3cb90139507210dde78ec76dbbd87f4434452bea786e467efcee59c523'
assert sha(G/'result.json')=='0c36c8cce4d1c649ae714838bc019aabd1ce98b940f80fd79243ecb8b5fbca46'
sys.path.insert(0,str(T))
from resource_lane import pin
lane=pin(8)
sys.path.insert(0,str(G))
import panels as p
from panels import q
import numpy as np, numba, chess
from numba import njit
sys.path.insert(0,str(F))
for k in ('zdense.py','zpaired.py','zeval.py','zboard.py','sl_spec.py'):
    assert sha(F/k)==read(T/'inputs.json')['engines']['dense'][k]
import zdense
assert zdense.AVX2 and Path(zdense.__file__).resolve().parent==F

@njit
def execute(rows,w,packed,mg,eg,phase,material):
    out=np.empty(len(rows),np.int32)
    acc=np.empty((2,1024),np.int16)
    for i in range(len(rows)):
        row=rows[i]
        count=0
        ph=0
        mg_score=0
        eg_score=0
        total=0
        for code in row[:32]:
            if code==768:break
            ph+=phase[code//64]
            total+=material[code//64]
            mg_score+=mg[code]
            eg_score+=eg[code]
            count+=1
        ph=min(24,ph)
        base=(mg_score*ph+eg_score*(24-ph))//24
        if row[35]:base=-base
        for pov in (0,1):
            black=pov^row[35]
            king=((row[34]>>8)^56) if black else (row[34]&255)
            region=768*(2*(king//16)+(king%8)//4)
            acc[pov,:]=w[-1,:]
            for j in range(count):
                code=int(row[j])
                if black:code=((code+384)%768)^56
                for k in range(1024):
                    acc[pov,k]+=w[region+code,k]
        bg=min(7,(count-2)//4)*zdense.STRIDE
        s=zdense.paired(acc[0],acc[1],packed[bg:bg+zdense.STRIDE],1024)
        score=(base+s*400//(65025*4096))*(208+total//120)//256
        out[i]=max(-20000,min(20000,score-score*row[33]//212))
    return out

def predict(weights,rows,reference):
    with np.load(weights,allow_pickle=False) as z:
        w=z['w1']
        if reference:
            assert sha(weights)==BASE and 'projection' not in z
            proj,bias,last=np.zeros((8,8,1024),np.int8),np.zeros((8,8),np.int32),np.zeros((8,8),np.int16)
        else:
            proj,bias,last=z['projection'],z['offset'],z['final']
            assert np.isfinite(last).all() and last.any()
        data=zdense.pack(w,z['w2'],proj,bias,last)
        return execute(rows,w,data,z['mg'],z['eg'],np.array([0,1,1,2,4,0]*2),np.array([100,320,330,500,900,0]*2))

def price(gap,truth):
    """Cost for choosing by sign. Zero player gap means a half-point tie."""
    return np.where(gap==0,np.abs(truth)*.5,np.where(np.sign(gap)==np.sign(truth),0,np.abs(truth)))

def player_cost(scores,root_delta):
    first,second=scores.reshape(-1,2).T
    # The opponent is to play in the scored children. Choose the cheaper reply.
    pick=np.where(first<second,0.,np.where(second<first,1.,.5))
    return np.maximum(0,root_delta)-pick*root_delta

def summary(x,y,t,groups,pc):
    result={}
    for name,mask in [('all',pc>0),('7-20',pc<=20),('21-28',(pc>=21)&(pc<=28)),('29-32',pc>=29)]:
        if not mask.any():continue
        base=price(x,t)[mask]
        trial=price(y,t)[mask]
        gain=base-trial
        ids,inv=np.unique(groups[mask],return_inverse=True)
        totals=np.bincount(inv,weights=gain)
        lengths=np.bincount(inv)
        rng=np.random.default_rng(SEED)
        draws=[]
        for _ in range(20):
            ix=rng.integers(0,len(ids),size=(1000,len(ids)))
            draws.append(totals[ix].sum(1)/lengths[ix].sum(1))
        result[name]=dict(n=len(gain),groups=len(ids),base=float(base.mean()),trial=float(trial.mean()),
            saved=float(gain.mean()),interval=np.quantile(np.concatenate(draws),[.025,.975]).tolist(),
            better=int((gain>0).sum()),worse=int((gain<0).sum()),changes=int((np.sign(x[mask])!=np.sign(y[mask])).sum()),
            gap_mae_base=float(abs(x[mask]-t[mask]).mean()),gap_mae_trial=float(abs(y[mask]-t[mask]).mean()),
            positive_groups=int((totals>0).sum()),negative_groups=int((totals<0).sum()))
    return result

def panels():
    a,z,counts=q.inputs()
    hist=p.games()
    colours=p.verify_played(hist)
    played=hist['rows'].reshape(-1,36)
    rows=np.ascontiguousarray(np.concatenate([a,played]))
    assert rows.shape==(218271,36) and rows.dtype==np.int16
    n=(rows[:,:32]!=768).sum(1)
    assert n.min()>=7 and n.max()<=32 and np.isin(rows[:,35],[0,1]).all()
    assert (np.diff((rows[:,:32]==768).astype(np.int8),axis=1)>=0).all()
    parent=p.product()
    base=predict(parent,rows,True)
    assert np.array_equal(base,np.r_[z['parent_test'],z['parent_teacher'],z['parent_holdout'],hist['first_parent'].reshape(-1)])
    spec=list(p.panels(dict(labels=z,games=hist,pc=counts)))
    assert dict((n,len(t)) for n,d,s,t,g,pc in spec)['primary']==4794
    return rows,base,spec,hist,colours

def split(values):
    border=837+2*(100418+1536)
    return dict(ev=values[837:border],played=values[border:])

def compare(base,trial,spec,hist):
    reports={}
    reference=read(G/'result.json')['analysis']
    arrays={'base':base,'trial':trial,'decision_ids':hist['id']}
    for name,pool,span,truth,groups,pc in spec:
        b=split(base)[pool].reshape(-1,2)[span]
        t=split(trial)[pool].reshape(-1,2)[span]
        if pool=='played':
            root=hist['prices'][span,int(name=='quiet_deep')].astype(float)
        else:
            root=-truth
        for scores in [b,t]:
            values=price(p.gap(scores),truth)
            assert np.array_equal(values,player_cost(scores,root))
            assert np.array_equal(values,player_cost(scores[:,::-1],-root))
        report=summary(p.gap(b),p.gap(t),truth,groups,pc)
        assert all(r['base']==reference[name][sub]['parent']['cost'] for sub,r in report.items())
        reports[name]=report
        arrays[name+'_evidence']=np.column_stack([b,t,truth,groups,pc])
        if pool=='played':arrays[name+'_id']=hist['id'][span]
        print(name,*(report['all'][k] for k in ('n','base','trial','saved','interval')),flush=True)
    return reports,arrays

def main(mode):
    assert mode in ('check','final')
    rows,base,spec,hist,colour=panels()
    pins=dict(q.pins)
    for n in ['features.py','panels.py','result.json']:pins[G.name+'/'+n]=sha(G/n)
    assert sha(F/'fast/ready.json')==KEY
    meta=dict(code=sha(R/'choices.py'),inputs=pins,rows=hashlib.sha256(rows).hexdigest(),
              reference=hashlib.sha256(base).hexdigest(),key=KEY,seed=SEED,lane=lane,colours=colour,
              versions=[sys.version.split()[0],np.__version__,numba.__version__,chess.__version__])
    if mode=='check':
        prior=read(G/'result.json')['analysis']
        for n,d,s,t,g,pc in spec:
            v=split(base)[d].reshape(-1,2)[s]
            cost=price(p.gap(v),t)
            assert np.array_equal(cost,player_cost(v,-t))
            assert np.array_equal(cost,player_cost(v[:,::-1],t))
            assert cost.mean()==prior[n]['all']['parent']['cost']
            print(n,len(t),float(cost.mean()))
        save('checked.json',meta)
        return
    assert read(R/'checked.json')==meta
    state=read(F/'pipeline.json')
    assert state['state']=='complete'
    report=read(W/'verified.json')
    model=W/'epoch-4.npz'
    assert sha(model)==report['exports']['epoch-4.npz']==state['weights']==read(W/'deltas.json')['weights']
    assert report['lock']==KEY+'-epochs-4' and report['steps']==198144
    trial=predict(model,rows,False)
    assert np.array_equal(trial[:837],report['scores']['dense8']['per_row'])
    results,arrays=compare(base,trial,spec,hist)
    store('decisions.npz',**arrays)
    loss=report['history'][-1]
    ref=p.V/'verified.json'
    assert sha(ref)=='283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242'
    parent=read(ref)['history'][-1]
    scores=report['scores']
    dl=loss/parent-1
    dm=scores['dense8']['mae']/scores['product1024']['mae']-1
    criteria=dict(loss=dl<=.05,mae=dm<=.05,played=results['primary']['all']['saved']>0,
                  other=dl<0 or results['archive']['all']['saved']>0)
    save('graded.json',dict(meta=meta,weights=sha(model),matched=sha(R/'decisions.npz'),
         report=sha(W/'verified.json'),loss=loss,reference_loss=parent,relative_loss=dl,
         relative_mae=dm,results=results,criteria=criteria,quality_pass=all(criteria.values())))
    print('loss, MAE relative',dl,dm,criteria)

if __name__=='__main__':main(sys.argv[1])
