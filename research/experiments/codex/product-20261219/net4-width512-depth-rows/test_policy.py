"""Synthetic examples only. Verify train score, action permissions and bootstrap."""
from policy import *
def test():
    rng=np.random.default_rng(811)
    g=[]
    for i in range(12):
        n=640
        x=np.zeros((n,64),np.int64)
        x[:,24]=rng.integers(-70,71,n)
        x[:,10]=rng.integers(0,2,n)
        x[:,4]=4
        x[:,5]=4
        x[:,6]=2
        choose=np.where(x[:,24]>-1,1,np.where(x[:,10]==1,2,0))
        can=np.column_stack((np.ones(n,bool),rng.random((n,2))>.2))
        cost=np.where(can,np.array([10,9,11]),10)
        target=np.where(can[np.arange(n),choose],choose,0)
        right=target[:,None]==np.array([0,1,2])
        pred=np.where(can,right,right[:,0,None])
        bad=np.repeat((~pred)[:,:,None],3,axis=2)
        d=dict(x=x,sample=n,nodes=100000,i=i,can=can,bad=bad,cost=cost,pred=pred,deep=np.ones((n,2),bool),target=target)
        d['mat']=stats(d)
        g.append(d)
    t,score=fit(g,range(len(g)))
    for d in g:assert np.array_equal(action(d,t),d['target'])
    b=evaluate(g,t,True)
    assert b['total']['policy']==0 and abs(score-b['metrics']['utility'])<1e-10
    assert b['ci']['utility'][0]>0
    for d in g:
        d['bad'][:,:,0]=d['bad'][:,0,0,None]
        d['cost'].fill(10)
        d['mat']=stats(d)
    assert fit(g,range(len(g)))==(0,0)
    print('synthetic test passed',t)
if __name__=='__main__':test()
