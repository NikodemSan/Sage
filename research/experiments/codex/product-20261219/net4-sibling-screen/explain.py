"""Recount a finished single pilot from raw deployed predictions. No selection on extra slices."""
from pathlib import Path
from collections import Counter
import hashlib,json
import numpy as np
D=Path(__file__).resolve().parent
T=D.parent/'net4-sibling-train'
R=T/'run'
def j(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pairs(data):
    a=data.astype(np.int64).reshape(-1,2)
    return a[:,1]-a[:,0]

def summarize(t,b,a,groups):
    assert t.shape==a.shape==b.shape==groups.shape and np.all(np.abs(t)<=300)
    # Independent child-ranking cost. First is preferred if child 0 is worth less to reply side.
    def cost(x):return np.where(x==0,.5*np.abs(t),np.where(x*t<0,np.abs(t),0.))
    old,new=cost(b),cost(a)
    gain=old-new
    assert np.all(np.isfinite(gain))
    def val(k):return float(np.mean(k))
    def sub(m):
        return dict(n=int(m.sum()),better=int((gain[m]>0).sum()),worse=int((gain[m]<0).sum()),
                    trial_cp=val(new[m]) if m.any() else None,parent_cp=val(old[m]) if m.any() else None,
                    contribution_cp=val(np.where(m,gain,0.)))
    def split(case):
        assert (sum(case.values())==1).all()
        result={k:sub(m) for k,m in case.items()}
        assert abs(sum(z['contribution_cp'] for z in result.values())-val(gain))<1e-10
        return result
    flip=b*a<0
    tie=(b==0)|(a==0)
    big=np.abs(t)>=50
    ix=np.unique(groups)
    assert len(ix)>1
    leave=[val(gain[groups!=k]) for k in ix]
    return dict(all=sub(np.ones(len(t),bool)),
                changes=split(dict(flip=flip,tie=tie,consistent=~flip & ~tie)),
                gap=split(dict(under_20=np.abs(t)<20,between_20_and_49=(np.abs(t)>=20)&~big,at_least_50=big)),
                agreement_before_after=[[int(((np.sign(b)==i)&(np.sign(a)==k)).sum()) for k in (-1,0,1)] for i in (-1,0,1)],
                gain_by_frame={str(int(k)):val(gain[groups==k]) for k in ix},
                leave_one_frame_out=[min(leave),max(leave)],positive_frames=sum(int(gain[groups==k].sum()>0) for k in ix))

def main():
    assert __debug__
    state=j(T/'status.json')
    rep=j(R/'result.json')
    assert state['stage']=='complete' and sha(R/'result.json')==state['result']
    assert state['gate']==rep['gate'] and state['warrants_games']==rep['warrants_games']==all(rep['gate'].values())
    assert state['weights']==rep['export']['weights']==sha(R/'candidate.npz')
    path=R/'comparison.npz'
    assert sha(path)==rep['checksums'][path.name]
    summary=dict(script=sha(Path(__file__)),fit=state['result'],data=sha(path),
                 original=rep['pins']['parent_model'],candidate=state['weights'],
                 original_gate=state['gate'],warrants_games=state['warrants_games'])
    with np.load(path,allow_pickle=False) as z:
        for name,targets,suffix,group in [('holdout','archive','holdout','holdout_frame'),
                                           ('sf18_500k','sf18_hi','teacher','sf18_frame'),
                                           ('sf18_120k','sf18_lo','teacher','sf18_frame')]:
            target=pairs(z[targets]).clip(-300,300)
            if name=='holdout':assert np.all((target>=10)&(target<=180))
            x=summarize(target,pairs(z['parent_'+suffix]),pairs(z['trial_'+suffix]),z[group])
            a,b=x['all'],rep[name]['regret_cp']
            assert rep[name]['rows']==a['n'] and len(x['gain_by_frame'])==rep[name]['frames']
            assert abs(a['parent_cp']-b['parent'])<1e-9 and abs(a['trial_cp']-b['trial'])<1e-9
            assert abs(a['contribution_cp']-b['parent_minus_trial'])<1e-9
            summary[name]=x
            print(name,'cp',a['contribution_cp'],'strict',x['changes']['flip'],'positive frames',x['positive_frames'])
    out=D/'explained.json'
    if not out.exists():
        with out.open('x') as f:json.dump(summary,f,allow_nan=False,sort_keys=True,indent=1)
    assert j(out)==summary
if __name__=='__main__':main()
