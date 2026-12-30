"""Operating characteristics for a fresh, single confirmation of one player.

Simplified fixed rate of informative pairs. Each such pair is a single
win and a draw, or a draw and a loss. Decisions in actual play also allow
sweeps. The first completed pawn comparison is never part of the test.
"""
import math
from functools import cache

N=180

@cache
def cutoff(m,alpha):
    # smallest margin giving a one-sided inclusive p <= alpha/1000
    s=0
    for j in range(m+1):
        s+=math.comb(m,j)
        if s*1000>alpha*(1<<m):
            return m-2*j+2
    raise AssertionError

def triangle(q,elo):
    d=4/(1+10**(-elo/400))-2
    assert abs(d)<q
    u=.5*(q+d)
    v=.5*(q-d)
    t=1-q
    # Trinomial by informative pairs m and signed margin z
    rows=[]
    for m in range(N+1):
        for w in range(m+1):
            p=math.comb(N,m)*math.comb(m,w)*u**w*v**(m-w)*t**(N-m)
            if p>=1e-18:rows.append((m,2*w-m,p))
    assert abs(sum(p for m,z,p in rows)-1)<1e-12
    return rows

def model(q,elo):
    rows=triangle(q,elo)
    single=sum(p for m,z,p in rows if z>=max(6,cutoff(m,25)))
    early=sum(p for m,z,p in rows if z>=max(6,cutoff(m,10)))
    maybe=[(m,z,p) for m,z,p in rows if 3<=z<max(6,cutoff(m,10))]
    more=sum(p for m,z,p in maybe)
    # Tail per informative count for stage two.
    tail=[[0.]*(N+2) for _ in range(N+1)]
    for m,z,p in rows:
        if z>0:tail[m][z]=p
    for line in tail:
        for j in range(N,0,-1):line[j]+=line[j+1]
    late=0.
    for m,z,p in maybe:
        late+=p*sum(tail[k][max(1,12-z,cutoff(m+k,15)-z)] for k in range(N+1))
    assert 0<=late<=more and more+early<=1+1e-12
    if elo==0:assert single<=.025 and early+late<=.025
    return single,early,more,early+late,(1+more)*N

if __name__=='__main__':
    print('q    Elo  single   early   more    total    expected pairs')
    for q in (22/180,31/180,40/180):
        for elo in (0,5,8,10,12,15,20):
            a,b,c,d,e=model(q,elo)
            print(f'{q:.3f} {elo:3d} {a:7.4f} {b:7.4f} {c:7.4f} {d:7.4f}    {e:6.1f}')
