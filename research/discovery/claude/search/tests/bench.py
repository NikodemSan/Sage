import sys
from common import *
d = sys.argv[1] if len(sys.argv)>1 and sys.argv[1]!='-' else None
D = int(sys.argv[2]) if len(sys.argv)>2 else 8
E,*_ = load(d)
fixed_depth(E, BENCH[0], 3)
tn=0; tt=0
for f in BENCH:
    mv,sc,n,t = fixed_depth(E,f,D)
    tn+=n; tt+=t
    print(f'{mv:6s} {sc:6d} n={n:9d} t={t:6.2f}s', flush=True)
print(f'TOTAL nodes={tn} time={tt:.2f}s nps={tn/tt:.0f}')
