"""Check the exact one-sided decision using two binomial counts after PGN verification."""
import json, sys
from math import comb
from pathlib import Path

if __name__=='__main__':
    assert __debug__ and sys.argv[1:]==['match']
    r=json.loads((Path(__file__).resolve().parent/'match-result.json').read_bytes())
    a,b,c,d,e=r['pentanomial']
    n=b+d
    k=a+e
    assert a+b+c+d+e==180 and r['games']==360
    delta=d-b+2*(e-a)
    assert r['points']==180+delta/2
    fav=sum(comb(n,i)*comb(k,j) for i in range(n+1) for j in range(k+1)
            if 2*i-n+2*(2*j-k)>=delta)
    ways=2**(n+k)
    assert fav==r['null_tail'] and ways==r['null_total'] and r['paired_p']==fav/ways
    assert r['decision']==('passes_competition_clock_test'
           if delta>=6 and 40*fav<=ways else 'does_not_clear_threshold')
    print('One-sided conditional probability',fav,ways,fav/ways,r['decision'])
