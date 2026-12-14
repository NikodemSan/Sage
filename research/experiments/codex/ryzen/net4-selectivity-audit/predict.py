from counts import *
def fit(x,y):
    # ridge logistic, fixed weak penalty on standardised features, no model selection
    u=x.mean(0);s=np.maximum(1.e-6,x.std(0))
    X=np.column_stack((np.ones(len(x)),(x-u)/s))
    w=np.zeros(X.shape[1])
    pen=np.eye(len(w))*10;pen[0,0]=0
    for i in range(30):
        p=1/(1+np.exp(-np.clip(X@w,-40,40)))
        dw=np.linalg.solve((X.T*(p*(1-p)))@X+pen,X.T@(p-y)+pen@w)
        w-=dw
        if np.max(abs(dw))<1.e-8:break
    assert i<29
    return w[0]-u@(w[1:]/s),w[1:]/s

def risk(selected=None):
    g,p,l,t,w=gather()
    m=p[:,10:98].reshape(-1,4,22)
    use=(t[:,:,0]!=0)&(w!=6)
    i,r=np.where(use)
    h=t[i,r];b=m[i,r]
    y=(h[:,15:18]>=0).all(1)&(h[:,9]==3)
    train=np.array([not CASES[j]['test'] for j in g[i]])
    d=p[i,1]; n=h[:,4]; gap=p[i,2]
    families=np.array([CASES[j]['eco'][:2] for j in g[i]])
    ld=np.maximum(0,d-1-(0.8+np.log(d)*np.log(n+1)/2.2).astype(int))
    first=w[i,r]
    # Count gate can co-occur with other gates. At effective depth zero SEE(0) is exact.
    fut=gap>=101+100*ld
    hist=h[:,6]<-3000*d
    see=(ld==0)&(b[:,13]==0)
    nominal=h[:,15]>=0
    features=dict(depth=d,rank=r,prior=n,deficit=np.clip(gap,-350,350),gapAbs=np.minimum(abs(gap),350),
        improving=p[i,4],cut=p[i,5],staticRank=h[:,6],special=h[:,7]>=88000000,
        priorQuiet=n-p[i,3],reducedDepth=ld)
    for k in range(1,5):features[names[k]]=first==k
    out={}
    for method in ['prior','tactical']:
        if method=='tactical':
            features['check']=b[:,12];features['safe']=b[:,13];features['threat']=b[:,10]
        x=np.column_stack(list(features.values())).astype(float)
        intercept,coef=fit(x[train],y[train].astype(float))
        z=x@coef+intercept
        threshold=np.quantile(z[train],.9)
        if selected is not None:
            selected[method]={(int(g[i[k]]),int(p[i[k],0]),int(r[k])) for k in np.flatnonzero((z>=threshold)&~train)}
        out[method]=dict(coef=dict(zip(features,map(float,coef))),intercept=intercept,threshold=threshold)
        for label,mask in [('dev',train),('test',~train)]:
            result={}
            for name,sel in [('all',mask),('selected',mask&(z>=threshold)),('countAll',mask&(first==1)),
                ('countSelected',mask&(first==1)&(z>=threshold)),('countOverlap',mask&(first==1)&(fut|hist|see)),
                ('countOverlapFirst',mask&(first==1)&(fut|hist|see)&(h[:,1]==1)&(np.cumsum(t[:,:,1],axis=1)[i,r]==1)),
                ('countOnlyD12',mask&(first==1)&(d<=2)&~(fut|hist|see))]:
                result[name]=dict(n=int(sel.sum()),hits=int(y[sel].sum()),nominal=int(nominal[sel].sum()),firstHitPositions=len(set(g[i[y&sel]])),
                    work=int(h[sel,18].sum()),families=len(set(families[sel])))
            out[method][label]=result
    return out
if __name__=='__main__':
    v=risk()
    save(R/'risk.json',v)
    print(v['prior']['test'],v['tactical']['test']['selected'])

