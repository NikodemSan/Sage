import sys
from common import *
d = sys.argv[1] if sys.argv[1]!='-' else None
D = int(sys.argv[2]); R=int(sys.argv[3]) if len(sys.argv)>3 else 3
E,*_ = load(d)
fixed_depth(E, BENCH[0], 3)
best=1e9
for r in range(R):
    tn=0; tt=0
    for f in BENCH:
        mv,sc,n,t = fixed_depth(E,f,D); tn+=n; tt+=t
    best=min(best,tt)
print(f'{d} nodes={tn} min_time={best:.3f}s nps={tn/best:.0f}')
