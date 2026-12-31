"""Selection uses training groups only. Estimate the affordable features together."""
import json
import numpy as np
from fit import fit,load,loss
from collect import COLUMNS
from build import HERE

if __name__ == '__main__':
    group,x,old,y,quiet=load()
    active=(group<252)&quiet
    names=COLUMNS[3:]
    # Opposite pawn/side and the last move are single loads. Minor is built in.
    # Avoid an additional attack map or multiple composite hashes per qsearch.
    pool=np.array([k in ('pawn','us','them','reply','four','opp_pawn','opp_us',
                         'opp_them','minor','last') for k in names])
    def estimates(mask):
        return np.stack([fit(x[m],y[m],old,mask) for i in range(4)
                         if (m:=active&(group%4!=i)).any()])
    cv=estimates(pool)
    stable=np.all(cv>0,axis=0)|np.all(cv<0,axis=0)
    # Charge an extra hash more than an extra read.
    thresholds=np.array([16 if k=='minor' else 10 for k in names])
    use=(old!=0)|(pool&stable&(np.abs(cv.mean(0))>=thresholds))
    floats=fit(x[active],y[active],old,use)
    # Partial pooling because online learning will change the residuals.
    b=np.round((.8*floats+.2*old)/2).astype(int)*2
    b=np.clip(b,-96,96)
    choice=dict(zip(names,b.tolist()))
    doc=dict(folds=cv.round(2).tolist(),fitted=floats.round(2).tolist(),weights=choice)
    for subset,idx in [('quiet',(group>=252)&quiet),('all',group>=252)]:
        doc[subset]=dict(stock=loss(x[idx],y[idx],old),chosen=loss(x[idx],y[idx],b))
    print(json.dumps(doc,indent=2))
    (HERE/'chosen.json').write_text(json.dumps(doc,indent=2)+'\n',newline='\n')
