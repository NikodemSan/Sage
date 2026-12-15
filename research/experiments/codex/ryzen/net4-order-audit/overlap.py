from analyze import *
# Exploratory overlap only. Counterfactual outcomes at entry are not labels of correctness.
def check():
    data=[]
    for i,c in enumerate(cases):
        with np.load(R/f'raw/{i:03}.npz') as a:
            L=a['loops'];p=a['probes']
            p=p[p[:,9]>=2]
            L=L[(L[:,8]&3==0)&(L[:,4]>=1)&(L[:,4]<=5)&(L[:,1]>=0)]
            L=L[L[:,0].argsort()]
            L=L[np.searchsorted(L[:,0],p[:,0])]
            m=p[:,10:98].reshape(-1,4,22)
            valid=np.arange(4)<p[:,9,None]
            hits=valid&(m[:,:,20]>=0)
            later=hits[:,1:].any(1)&~hits[:,0]
            data.extend(np.column_stack((np.full(len(p),i),p[:,1],p[:,3],L[:,5],L[:,7],hits.any(1),later,((m[:,:,13]>0)&hits).any(1),((m[:,:,12]>0)&hits).any(1),p[:,2],p[:,4])))
    i,d,n,kind,nq,anyhit,later,safe,ch,gap,impr=np.array(data).T
    out={}
    for name,part in [('dev',np.array([not cases[j]['test'] for j in i])),('test',np.array([cases[j]['test'] for j in i]))]:
        out[name]={}
        for key,mask in [('all',d>0),('first',n==0),('after',n>0),('shallow',d<=2),('mid',d>=3)]:
            a=part&mask
            b=a&(kind==0)
            c=b&(anyhit==1)
            e=c&(nq==0)
            limit=(3+d*d)//(2-impr)
            lmr=np.maximum(0,d-1-(0.8+np.log(d)*np.log(n+1)/2.2).astype(int))
            count=e&(n>=limit)
            futile=e&~count&(gap>=101+100*lmr)
            out[name][key]=dict(sets=a.sum(),failLow=b.sum(),probeCut=c.sum(),firstFailed=(c&(later==1)).sum(),noQuiet=e.sum(),
                noQuietCount=count.sum(),noQuietFutile=futile.sum(),safe=(c&(safe==1)).sum(),check=(c&(ch==1)).sum(),positions=len(np.unique(i[c])))
    save('overlap.json',out)
    print(out['test'])
if __name__=='__main__':check()
