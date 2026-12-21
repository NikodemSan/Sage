"""Independent system Python CPU deployment and screen recount after the final export."""
from pathlib import Path
import sys,os,json,hashlib
R=Path(__file__).resolve().parent
D=R.parent
T=R/'run'
S=D/'net4-sibling-source/pilot'
Q=D/'net4-product-pv-quality'
A=D/'net4-product-pv-source'
M=D/'net4-product-review12'
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert __debug__ and sha(M/'quality.py')=='0af58bc621d5a6a55bc6cf37facdd5517784325290c82ba74e5bf3d8b5831988'
sys.path.insert(0,str(M))
import quality as m
from quality import np
def stats(teacher,old,new,groups,clip):
    y,a,b=[np.asarray(v,dtype=np.float64).reshape(-1,2) for v in (teacher,old,new)]
    assert len(groups)==len(y)
    if clip:y,a,b=[np.clip(x,-500,500) for x in (y,a,b)]
    def regret(x):
        u=x[:,1]-x[:,0]
        v=y[:,1]-y[:,0]
        wrong=(np.sign(v)!=np.sign(u))&(u!=0)
        return np.minimum(abs(v),300)*np.where(u==0,.5,wrong.astype(float))
    mae=lambda x:np.abs(x-y).sum(1)*.5
    ids=sorted(set(groups.tolist()))
    assert len(ids)==16
    d=np.random.default_rng(20122626).multinomial(16,[1/16]*16,size=20000)
    out={'n':len(y)}
    for k,metric in [('mae',mae),('cost',regret)]:
        x,z=metric(a),metric(b)
        change=x-z
        count=np.array([(groups==g).sum() for g in ids])
        gain=np.array([change[groups==g].sum() for g in ids])
        dist=(d*gain).sum(1)/(d*count).sum(1)
        out[k]=dict(parent=float(x.mean()),trial=float(z.mean()),gain=float(x.mean()-z.mean()),
            interval=np.percentile(dist,[2.5,97.5]).tolist(),positive_frames=int(sum(gain>0)))
    return out
def equal(a,b):
    if isinstance(a,dict):
        assert set(a)==set(b)
        for k in a:equal(a[k],b[k])
    else:np.testing.assert_allclose(a,b,rtol=0,atol=1e-10)
def main():
    pre=read(R/'preflight.json')
    assert pre['zero_export'] and pre['roundtrip'] and pre['peak_mib']<4096 and len(pre['parity'])==2
    assert all(x['exact_outputs']==16384 and max(x['gradient_relative_error'])<5e-6 for x in pre['parity'])
    assert pre['actual_steps']==465 and pre['train_pairs']==1901669 and pre['holdout_pairs']==123294
    for name,h in pre['inputs']['files'].items():assert sha(D/name)==h
    rec=read(T/'result.json');fit=rec['fit']
    assert rec['pins']==pre['inputs'] and rec['export']['accumulator_bound']<32767
    assert fit['lock']==sha(R/'preflight.json') and fit['step']==fit['total']==465 and fit['pairs']==1901669
    assert .99*3809280<=fit['used_replay']<=3809280 and fit['initial_step']==198144
    for name,h in rec['checksums'].items():assert sha(T/name)==h
    weights=rec['export']['weights']
    assert weights==sha(T/'candidate.npz')==rec['engine']['trial']['sha256']
    delta=read(T/'incremental.json')
    assert delta['weights']==weights and delta['compared']['legal']==23859 and delta['direct']['queries']==25541
    test=read(D/'net4-product1024/test.json')
    assert len(test)==837 and sha(D/'net4-product1024/test.json')=='bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9'
    x=np.array([m.encode(v['fen']) for v in test],np.int16)
    cp=np.array([r['cp'] for r in test])
    y=read(D/'net4-sibling-labels/probes.json')
    p=read(Q/'probe.json')
    e=np.array([m.encode(t[0]) for r in y for t in r['child']]+[m.encode(u['fen']) for r in p for u in r['lines']],np.int16)
    sframe=np.array([r['frame'] for r in y+p])
    assert len(e)==6144
    h=read(S/'manifest.json')['arrays']['holdout']
    f=read(A/'prepared.json')['holdout']
    def arr(d,item):
        path=d/item['path']
        assert sha(path)==item['sha256']
        return np.load(path,allow_pickle=False)
    held=np.concatenate((arr(S,h),arr(A,f['rows']))).reshape(-1,36)
    frame=np.concatenate((arr(S,h['source'])[:,0],arr(A,f['source'])[:,0]))
    assert len(held)==246588 and len(frame)==123294
    records=dict(np.load(T/'comparison.npz',allow_pickle=False))
    for k,v in [('sf18_frame',sframe),('holdout_frame',frame),('archive',held[:,32])]:
        assert np.array_equal(records[k],v)
    prior=dict(np.load(D/'net4-sibling-train/run/comparison.npz',allow_pickle=False))
    fresh=dict(np.load(Q/'scores.npz',allow_pickle=False))
    for k,index in [('sf18_hi',2),('sf18_lo',1)]:
        assert np.array_equal(records[k],np.r_[prior[k],fresh['sf'][:,:,index].ravel()])
    net=[D/'net4-product1024/fast/run-4/epoch-4.npz',T/'candidate.npz']
    assert sha(net[0])=='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'!=weights
    scores={}
    for name,path in zip(('parent','trial'),net):
        z=dict(np.load(path,allow_pickle=False))
        assert z['w1'].shape==(6145,1024) and np.array_equal(z['b1'],z['w1'][-1])
        contract=json.loads(str(z['metadata']))['contract']
        assert contract['name']=='sage-k8-product1024'
        pred=m.compute(np.vstack((x,e,held)),z['w1'],z['w2'].reshape(8,1025).astype(np.int64),z['mg'],z['eg'],
                       np.array([0,1,1,2,4,0]*2),np.array([100,320,330,500,900,0]*2),1)
        for k,v in [('test',pred[:837]),('teacher',pred[837:6981]),('holdout',pred[6981:])]:
            assert np.array_equal(records[name+'_'+k],v)
        scores[name]=float(abs(pred[:837]-cp).mean())
        assert scores[name]==rec['engine'][name]['mae'] and rec['engine'][name]['exact']==837
    panel={}
    for title,target,which,frames,cut in [('archive','archive','holdout',frame,100418),
                                           ('sf18_500k','sf18_hi','teacher',sframe,1536),
                                           ('sf18_120k','sf18_lo','teacher',sframe,1536)]:
        panel[title]={}
        for label,sl in [('combined',slice(None)),('quiet',slice(0,cut)),('continuations',slice(cut,None))]:
            u,v,w=[records[key].reshape(-1,2)[sl] for key in (target,'parent_'+which,'trial_'+which)]
            panel[title][label]=stats(u,v,w,frames[sl],title!='archive')
        equal(panel[title],rec[title])
    archive=panel['archive'];teacher=panel['sf18_500k']['combined']
    mae=archive['combined']['mae'];cost=archive['combined']['cost']
    val=rec['validation']
    assert val['parent']==pre['anchor_loss']
    gate=dict(absolute=mae['trial']<=.99*mae['parent'] and mae['interval'][0]>0,
        both=min(archive[x]['mae']['gain'] for x in ('quiet','continuations'))>0,
        preference=cost['gain']>=.10 and cost['interval'][0]>0,
        retained=min(archive[x]['cost']['gain'] for x in ('quiet','continuations'))>=-.10,
        stock=teacher['mae']['gain']>0 and teacher['cost']['gain']>=-.50,
        replay_validation=val['trial']/val['parent']<=1.01,external_mae=scores['trial']-scores['parent']<=1)
    assert gate==rec['gate'] and rec['warrants_games']==all(gate.values())
    output=dict(verified=True,script=sha(R/'recount.py'),verifier=sha(M/'quality.py'),result=sha(T/'result.json'),
        pin=sha(net[0]),export=weights,queries_per_model=837+6144+246588,screen=panel,gate=gate,
        loss=val,protected=scores,warrants_games=all(gate.values()))
    a=R/'audit.json'
    if a.exists():assert read(a)==output
    else:a.open('x',encoding='ascii',newline='\n').write(json.dumps(output,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print(sha(a),gate,archive['combined'],teacher,scores,val)
if __name__=='__main__':main()
