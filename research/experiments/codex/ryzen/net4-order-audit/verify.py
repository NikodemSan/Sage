from analyze import *
def verify():
    rows=[]
    for i,c in enumerate(cases):
        with np.load(R/f'raw/{i:03}.npz') as data:
            L=data['loops'];p=data['probes']
            scope=(L[:,8]&3==0)&(L[:,4]>=1)&(L[:,4]<=5)&(L[:,1]>=0)
            L=L[scope]
            ix=L[:,0].argsort()
            L=L[ix]
            assert (np.diff(L[:,0])>0).all()
            link=L[np.searchsorted(L[:,0],p[:,0])]
            assert np.all(link[:,0]==p[:,0]) and np.all(link[:,4]==p[:,1]) and np.all(link[:,9]==p[:,6])
            assert np.all((link[:,8]&4)//4==p[:,5])
            m=p[:,10:98].reshape(-1,4,22)
            assert np.all(m[:,:,0].astype(bool).sum(1)==p[:,9])
            assert all(len(set(r[:k]))==k for r,k in zip(m[:,:,0],p[:,9]))
            # Without a previous legal sibling the first quiet gets the same depth and window in normal play.
            mask=(p[:,3]==0)&(p[:,9]>0)
            actual=(link[:,5]==3)&(link[:,6]==1)
            assert np.all(actual[mask]==(m[mask,0,20]>=0))
            assert np.all((link[:,3]-link[:,1])[mask&actual]==m[mask&actual,0,21])
            rows.append([len(p),mask.sum(),(mask&actual).sum(),(p[:,9]>=2).sum(),p[:,9].sum()])
    print(np.sum(rows,axis=0))
    save('validation.json',dict(totals=np.sum(rows,axis=0),by_case=rows))
if __name__=='__main__':verify()
