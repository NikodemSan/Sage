"""Do candidate effects distinguish the moves or shift both together?
Exact paired decomposition with no regression, choice of coefficients or fitting.
"""
from games import R,D,sha,read,emit
from opportunities import inputs
import numpy as np
def saved(file,h):
    assert sha(file)==h
    return dict(np.load(file,allow_pickle=False))
def compare(scores,gt,idx,sel):
    # arrays of (pairs, 2 actions, networks), in the same perspective as gt.
    a=scores[sel].astype(float);t=gt[sel].astype(float)
    assert np.isfinite(a).all() and np.isfinite(t).all()
    group,g=np.unique(idx[sel],return_inverse=True)
    n=len(group)
    weights=np.random.default_rng(21122605).multinomial(n,np.full(n,1/n),size=5000).astype(float)
    den=weights@np.bincount(g)
    def measure(u):
        x=np.stack([np.bincount(g,weights=v,minlength=n) for v in u.T],axis=1)
        ci=np.quantile((weights@x)/den[:,None],[.025,.975],axis=0)
        return [dict(mean=float(u[:,j].mean()),ci=ci[:,j].tolist()) for j in range(u.shape[1])]
    err=a-t[:,:,None]
    center=err.mean(1)
    half=(err[:,1]-err[:,0])/2.
    full_sq=(err**2).mean(1)
    assert np.allclose(center**2+half**2,full_sq)
    delta=a-a[:,:,[0]]
    shift=(delta.mean(1)**2).mean(0)
    separate=(((delta[:,1]-delta[:,0])/2)**2).mean(0)
    assert np.allclose(shift+separate,(delta**2).mean((0,1)))
    def gain(u):return u[:,[0]]-u
    summary=dict(mae_gain=measure(gain(abs(err).mean(1))),
        difference_mae_gain=measure(gain(2*abs(half))),
        squared_center_gain=measure(gain(center**2)),squared_difference_gain=measure(gain(half**2)))
    out={}
    for j,k in enumerate(['P','512','2048','Cross','Relative','Absolute']):
        x=out[k]={m:v[j] for m,v in summary.items()}
        x.update(shift_rms=float(shift[j]**.5),difference_rms=float(2*separate[j]**.5),
          same_fraction=float(shift[j]/(shift[j]+separate[j])) if j else None,
          changed=int((np.sign(a[:,1,j]-a[:,0,j])!=np.sign(a[:,1,0]-a[:,0,0])).sum()),
          mean_abs_adjustment=float(np.abs(delta[:,:,j]).mean()),
          same_order_with_ties=int(((a[:,1,j]>a[:,0,j])==(a[:,1,0]>a[:,0,0])).sum()))
    return dict(groups=n,n=len(a),summary=out)
def historical():
    f=saved(R/'frozen.npz','c1b15df68b59dd206ce30bb78ffb8f61078ab71754e2e34bfa8c497259ff7391')
    t=saved(R/'fits.npz','81dd1abde4da1f0adee8a7d0e2a3dbcebd9390d533756690222b7347baec87c3')['values']
    z=saved(D/'net4-product-transfer/scores.npz','af315838991aa92cedffd060d022f41b9fca6133ee705b5c65e88eac434a2855')
    at=len(f['meta']);out={}
    rows,_=inputs()
    grades=np.array([[rows[i]['first'][m]['cp'] for m in ['played','alt']] for i in z['id']]).clip(-300,300)
    assert np.array_equal((grades[:,1]-grades[:,0]).clip(-300,300),z['prices'][:,0])
    for field,sign in [('first',-1),('reply',1)]:
        a=f[field]
        b=t[at:at+2*len(a)].reshape(-1,2,3);at+=len(a)*2
        assert np.array_equal(a[:,:,0],b[:,:,0])
        # Original mover: minimize opponent's assessment at the first child.
        scores=np.concatenate((a,b[:,:,1:]),axis=2).astype(float)*sign
        pc,quiet,ans,ok,deep=z['tags'].T
        yes=((quiet*ans)==1)&((ok==1) if field=='reply' else True)
        for name,part in [('quiet',yes),('crowded',yes&(pc>=21)),('matched',yes&(pc>=21)&(ok==1))]:
            out[field+'_'+name]=compare(scores.clip(-300,300),grades,z['groups'],part)
    return out
def earlier():
    q=D/'net4-product-review12'
    a=saved(q/'earlier.npz','2f2e75806372f2329ebfded8322d939c2aebd57bf198cb1794e2dce8e9740ec1')
    x=saved(q/'cross.npz','7e9670bba547226fdc91b9430f90961b02b169536aa6095e109395bd1c54fb0d')
    old=saved(D/'net4-sibling-train/run/comparison.npz','c680a2286a20f9b4949e2d496e80335b43d389ee9bd701d0e41f2ac4dbd602ba')
    new=saved(D/'net4-product-value/run/comparison.npz','2747722fea33b2cfc5c62630b14da7174fe3afc6c824f2238d5011b9a52a9cb6')
    r={}
    for pane,field,frame,sl,key in [('archive','holdout','holdout_frame',slice(3909,None),'archive'),
        ('sf500','teacher','sf18_frame',slice(837,3909),'sf18_hi')]:
        n=len(old[key])
        assert np.array_equal(a['product'][sl],old['parent_'+field])
        for tag in [key,'parent_'+field,frame]:assert np.array_equal(old[tag],new[tag][:len(old[tag])])
        vals=np.stack([a['product'][sl],a['wide'][sl],a['double'][sl],x['cross'][sl],
            old['trial_'+field],new['trial_'+field][:n]],axis=1).reshape(-1,2,6)
        truth=old[key].reshape(-1,2)
        r[pane]=compare(vals,truth,old[frame],np.ones(len(truth),bool))
    return r
def main():
    assert __debug__
    out=historical()|earlier()
    emit('changes.json',out)
    for k,v in out.items():
        print(k,v['n'])
        for label in ['512','2048','Relative','Absolute']:
            z=v['summary'][label]
            print(label,*[round(z[n],3) for n in ['same_fraction','shift_rms','difference_rms','changed']],
                  *[round(z[n]['mean'],3) for n in ['mae_gain','difference_mae_gain','squared_center_gain','squared_difference_gain']])
if __name__=='__main__':main()
