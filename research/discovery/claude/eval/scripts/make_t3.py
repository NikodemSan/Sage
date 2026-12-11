import re,sys
p='<scratch>/eval/t3/'
s=open(p+'zeval.py').read()
# instrument nn_push: counters in st[8..13]
s=s.replace("""    fr=m&M_FROM; to=(m&M_TO)>>7; p=bd[fr]; promo=(m&M_PROMO)>>14
""","""    fr=m&M_FROM; to=(m&M_TO)>>7; p=bd[fr]; promo=(m&M_PROMO)>>14
    if m&F_EP: st[8]+=1
    if m&F_CASTLE: st[9]+=1
    if promo: st[10]+=1
    if promo and bd[to]!=0: st[11]+=1
    if promo and promo!=5: st[12]+=1
""",1)
s=s.replace("""            newbucket=region(sq,nb); acc[child,side,h+2]=int(newbucket!=bucket); bucket=newbucket
""","""            newbucket=region(sq,nb); acc[child,side,h+2]=int(newbucket!=bucket)
            if newbucket!=bucket: st[13]+=1
            bucket=newbucket
""",1)
# instrument evaluate
s=s.replace("""    ensure(bd,acc,ply,0,w1); ensure(bd,acc,ply,1,w1)
    count=acc[ply,0,h+15]""","""    ensure(bd,acc,ply,0,w1); ensure(bd,acc,ply,1,w1)
    fresh=np.zeros((1,2,h+16),np.int32)
    nn_refresh(bd,fresh,0,w1,w1[0])
    st[14]+=1
    bad=0
    for sd in range(2):
        for k in range(h):
            if fresh[0,sd,k]!=acc[ply,sd,k]: bad|=1
        if fresh[0,sd,h+1]!=acc[ply,sd,h+1]: bad|=2
    for k in range(12,16):
        if fresh[0,0,h+k]!=acc[ply,0,h+k]: bad|=4
    for k in range(12,14):
        if fresh[0,1,h+k]!=acc[ply,1,h+k]: bad|=8
    if bad: st[15]+=1
    count=acc[ply,0,h+15]""",1)
open(p+'zeval.py','w').write(s)
z=open(p+'zsearch.py').read()
z=z.replace("""    count=acc[ply,0,w1.shape[1]+15]
    if count>4: return False""","""    count=acc[ply,0,w1.shape[1]+15]
    tc=0
    for i in range(64):
        if bd[SQ120[i]]>0: tc+=1
    if tc!=count:
        raise ValueError('piece count metadata mismatch')
    if count>4: return False""",1)
open(p+'zsearch.py','w').write(z)
print('patched')
