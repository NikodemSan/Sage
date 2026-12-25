"""Route the archived menus through the exact release entry point. Recompare every score."""
from resource_lane import pin
from build import verify,R,Q,P,sha,persist,read
import sys
import hashlib


def check():
    lane=pin(10)
    lock=verify(['trial','cap_trial'])
    assert sha(R/'trial'/'zquiet.py')==sha(R/'cap_trial'/'zquiet.py')
    sys.path.insert(0,str(R/'trial'))
    import numpy as np
    import numba
    import zquiet as z
    assert hashlib.sha256(z.WEIGHTS.tobytes()).hexdigest()==read(P/'coefficients.json')['table_sha256']
    assert sha(P/'heldout.json')=='bbe550992c04bf7fc5755bad0ffe98cf3ae2ace9738b711b60e05c1e90975f52'
    assert sha(P/'fitcheck.json')==read(P/'heldout.json')['freeze']
    assert sha(Q/'all.json')==read(P/'heldout.json')['collection']
    refs = read(P/'fitcheck.json')['roots']+read(P/'heldout.json')['roots']
    assert len(refs)==360

    @numba.njit
    def rerank(x):
        scores = np.empty(len(x),np.int32)
        mv = np.zeros(256,np.int32)
        sc = np.zeros(256,np.int32)
        bd = np.full(120,-1,np.int8)
        history = np.zeros((2,14400),np.int32)
        cont = np.zeros((1560,1560),np.int16)
        i = 0
        groups = 0
        while i < len(x):
            groups += 1
            v = x[i]
            side,prev,prev2 = v[4],v[12],v[13]
            king = 0
            for j in range(64):
                p = (v[14+j//16] >> ((j%16)*4)) & 15
                sq = 21+j%8+(j//8)*10
                bd[sq] = p
                if p == 12-side*6:
                    king = sq
            last = i
            while last<len(x) and x[last,39]==x[i,39]:
                last += 1
            n = last-i
            assert n+3<=256 and king and -1<=prev<1560 and -1<=prev2<1560
            mv[0]=0
            sc[0]=731
            for j in range(n):
                row=x[i+j]
                m=row[19]
                mv[j+1]=m
                sc[j+1]=row[22]
                fr=m&127
                to=(m>>7)&127
                pt=bd[fr]*120+to
                assert 0<=pt<1560
                history[side,fr*120+to]=row[23]
                if prev>=0:
                    cont[prev,pt]=row[24]
                if prev2>=0:
                    cont[prev2,pt]=row[25]
            # Verify prefix, losing capture and underpromotion sentinels.
            mv[n+1]=1<<17
            mv[n+2]=2<<14
            sc[n+1]=-49991000
            sc[n+2]=-60000000
            z.rank_remaining(bd,mv,sc,1,n+3,side,king,v[10],prev,prev2,history,cont)
            assert sc[0]==731 and sc[n+1]==-49991000 and sc[n+2]==-60000000
            for j in range(n):
                assert mv[j+1]==x[i+j,19] and -49000000<sc[j+1]<88000000
                assert (sc[j+1]&1)==int(x[i+j,22]>=88000000)
                scores[i+j]=sc[j+1]>>1
            i=last
        return scores,groups

    menus = options = flags = 0
    per = []
    for idx,(r,t) in enumerate(zip(read(Q/'all.json')['logs'],refs,strict=True)):
        assert idx==r['slot']==t['slot']
        p=Q/'rows'/('%s%03d.npz'%(r['group'],idx))
        assert sha(p)==r['sha']
        with np.load(p,allow_pickle=False) as ar:
            x=ar['x']
        s,n=rerank(x)
        h=hashlib.sha256(s.tobytes()).hexdigest()
        assert h==t['score_sha256'] and n==r['nonempty']
        options+=len(s)
        menus+=n
        flags+=int((x[:,22]>=88000000).sum())
        per.append([idx,n,len(s),h])
    assert options==1661193
    persist(R/'rank-check.json',dict(input=lock,lane=lane,script=sha(R/'check_rank.py'),
            controls=per,menus=menus,options=options,flags=flags))
    print('release rank and flags verified',menus,options,flags)


if __name__=='__main__':
    assert __debug__
    check()
