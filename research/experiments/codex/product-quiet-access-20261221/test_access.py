"""Small checks on the interpretation of the parent null window."""
import numpy as np
from opportunity import groups


def pair(n, replies, marks, best, done=1):
    rows=np.zeros((2,40),dtype=np.int64)
    rows[:,[3,7,10,35,36,39]]=[4,20,26,best,done,n]
    rows[:,[27,29]]=replies
    rows[:,31]=marks
    rows[marks.index(2) if 2 in marks else 0,32]=best
    return rows


def test():
    lo=[19,20]
    hi=[21,22]
    uncertain=[30,20]
    p=pair(0,[lo,hi],[2,1],20)
    q=pair(1,[lo,hi],[2,2],18)
    z=pair(2,[lo,hi],[2,0],21)
    u=pair(3,[lo,uncertain],[2,1],20)
    k=pair(4,[lo,hi],[1,1],20)
    c=pair(5,[lo,hi],[1,1],20)
    c[1,28]=-250000
    i=pair(6,[lo,hi],[3,0],0,0)
    s=groups(np.vstack([p,q,z,u,k,c,i]))
    assert s['all']==s['crowded']==s['deeper']
    a=s['all']
    assert (a['nonempty'],a['eligible'],a['capped'])==(7,5,1)
    assert a['first_fails_later_pass']==4 and a['ordinary_cut']==1
    assert a['pruned_miss']==2 and a['tried_miss']==1
    assert a['pruned_and_none_tried']==1 and a['both_miss']==0
    print('ok')


if __name__=='__main__':
    test()
