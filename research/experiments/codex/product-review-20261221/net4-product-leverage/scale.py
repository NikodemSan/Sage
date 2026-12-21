"""Follow-up to changes.py. Equalize RMS gaps without accessing labels.
Scaling a signed difference by a positive scalar cannot improve its ordering.
"""
from games import R,sha,emit
import changes as ch
import numpy as np
def components(scores,gt,idx,sel):
    a=scores[sel].astype(float);t=gt[sel].astype(float)
    g=a[:,1]-a[:,0]
    rms=np.sqrt(np.mean(g**2,axis=0))
    equal=g*rms[0]/rms
    # Non-directed control: matching the candidate spread by changing parent scale alone.
    scaled=g[:,[0]]*rms/rms[0]
    assert np.array_equal(np.sign(equal),np.sign(g)) and (np.sign(scaled)==np.sign(g[:,[0]])).all()
    y=(t[:,1]-t[:,0])[:,None]
    raw=abs(g-y)
    ideal=abs(g[:,[0]]-y)
    no_reorder=abs(scaled-y)
    adj=abs(equal-y)
    assert np.allclose((ideal-raw),(ideal-no_reorder)+(no_reorder-raw))
    group,h=np.unique(idx[sel],return_inverse=True)
    n=len(group)
    draws=np.random.default_rng(21122606).multinomial(n,np.full(n,1/n),size=10000).astype(float)
    denom=draws@np.bincount(h)
    def summary(mat):
        s=np.stack([np.bincount(h,weights=v,minlength=n) for v in mat.T],axis=1)
        ci=np.quantile((draws@s)/denom[:,None],[.025,.975],axis=0)
        return [dict(mean=float(v.mean()),ci=ci[:,j].tolist()) for j,v in enumerate(mat.T)]
    s=dict(raw_gain=summary(ideal-raw),scale_alone=summary(ideal-no_reorder),
        benefit_beyond_scale=summary(no_reorder-raw),at_parent_rms=summary(ideal-adj))
    return dict(n=len(g),groups=n,parent_mae=float(ideal.mean()),target_rms=float(np.sqrt(np.mean(y**2))),
        models={k:dict(rms=float(rms[j]),ratio=float(rms[j]/rms[0]),**{name:col[j] for name,col in s.items()})
        for j,k in enumerate(['P','512','2048','Cross','Relative','Absolute'])})
def main():
    assert __debug__
    ch.compare=components
    v=ch.historical()|ch.earlier()
    prior=ch.read(R/'changes.json')
    assert sha(R/'changes.json')=='c2609b55cba5c2369756fe01b42c173cacbec90e33bbcc86c52b42fafe589e15'
    for k,row in v.items():
        for name,q in row['models'].items():
            assert q['raw_gain']['mean']==prior[k]['summary'][name]['difference_mae_gain']['mean']
    emit('scale.json',v)
    for k in ('first_crowded','reply_crowded','first_quiet','archive','sf500'):
        row=v[k];print(k,'target RMS',round(row['target_rms'],2),'parent',round(row['models']['P']['rms'],2))
        for j in ['512','2048','Relative','Absolute']:
            a=row['models'][j]
            print(j,round(a['ratio'],3),*[round(a[f]['mean'],3) for f in ('raw_gain','scale_alone','benefit_beyond_scale','at_parent_rms')],
                  np.round(a['benefit_beyond_scale']['ci'],3).tolist())
if __name__=='__main__':main()
