"""Spot-check and enumerate small suffixes against the real picker."""
import itertools

def check():
    import zsearch as z, numpy as np
    assert z.CAN_SHORTEN
    board=np.zeros(120,np.int8)
    scratch=np.zeros(128,np.int32)
    p=z.M_PROMO & -z.M_PROMO
    f=z.F_CAPTURE
    quiet=0
    kinds=[(quiet,71),(quiet,0),(f,-50),(f,-41),(p,-50),(5*p,73),(f|2*p,-70)]
    prefix=[(12,z.SC_TRIED),(14,z.SC_SKIPPED)]
    def arr(tail):
        rows=prefix+[(m|(20+i),s) for i,(m,s) in enumerate(tail)]
        return np.array(rows,np.int32).T.copy()
    def picked(m,s,n):
        moves=[]
        for i in range(2,n):
            move=z.pick_next(board,m,s,n,i,scratch)
            if move & (z.F_CAPTURE|z.M_PROMO):
                moves.append((move,s[i]))
        return moves
    tested=changed=0
    for n in range(6):
        for tail in itertools.product(kinds,repeat=n):
            mv,sc=arr(tail)
            end=z.tactical_tail(mv,sc,2,n+2)
            assert 2<=end<=n+2 and list(zip(mv,sc))[:2]==prefix
            assert picked(mv,sc,end)==picked(*arr(tail),n+2)
            tested+=1
            changed+=int(end<n+2)
    for tail in [[(0,0),(f,z.SC_GOOD_CAP)],[(0,0),(f,-1),(p,-1)],[(f,-1),(0,0),(5*p,-2),(f|p,-3)]]:
        a=arr(tail)
        old=a.copy()
        assert z.tactical_tail(*a,2,len(tail)+2)==len(tail)+2 and np.array_equal(a,old)
    assert changed>0
    return dict(enumerated=tested,shortened=changed,fallback=3)
