"""Robust ridge in cp. Rows grouped by the source game, last quarter held out."""
import gzip, json
from build import HERE
from collect import COLUMNS
import numpy as np

def load():
    with gzip.open(HERE/'samples.jsonl.gz','rt') as f:
        rows = [json.loads(l) for l in f]
    d = np.array([[r[0]]+r[2:] for r in rows],dtype=float)
    raw, stock = d[:,1],d[:,2]
    x = d[:,4:-2]/1024
    old = np.array([32,32,32,32,20]+[0]*10)
    assert np.all(raw+np.floor(x@old)==stock)
    return d[:,0],x,old,d[:,-2]-raw,d[:,-1]==1

def fit(x,y,prior,mask):
    b = prior.copy().astype(float)
    cols=np.flatnonzero(mask)
    z=x[:,cols]
    for _ in range(24):
        w = np.minimum(1,55/np.maximum(abs(y-z@b[cols]),1))
        b[cols]=np.linalg.solve(z.T@(w[:,None]*z)+np.eye(len(cols))*16,z.T@(w*y)+16*prior[cols])
    return b

def loss(x,y,b):
    a=abs(y-np.floor(x@b))
    return dict(mae=round(float(a.mean()),4),huber=round(float(np.where(a<55,a*a/110,a-27.5).mean()),4),
                median=round(float(np.median(a)),2))

if __name__=='__main__':
    group,x,old,y,quiet=load()
    train=group<252
    print(len(y),len(np.unique(group)),int(quiet.sum()),COLUMNS[3:])
    models={'stock':old,'raw':old*0}
    for name,n in [('simple',5),('reverse',8),('full',15)]:
        models[name]=fit(x[train&quiet],y[train&quiet],old,np.arange(15)<n)
    models['all']=fit(x[train],y[train],old,np.arange(15)<15)
    out={}
    for name,b in models.items():
        out[name]=dict(weights=b.round(2).tolist())
        for label,idx in [('train',train&quiet),('quiet',~train&quiet),('all',~train)]:
            out[name][label]=loss(x[idx],y[idx],b)
        print(name,b.round(1),out[name]['quiet'],out[name]['all'])
    (HERE/'fit.json').write_text(json.dumps(dict(columns=COLUMNS[3:],rows=len(y),quiet=int(quiet.sum()),
        training=int((train&quiet).sum()),models=out),indent=2)+'\n',newline='\n')
