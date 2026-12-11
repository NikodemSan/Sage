import numpy as np, sys
z=np.load(sys.argv[1] if len(sys.argv)>1 else 'weights.npz')
for k in [f for f in z.files if z[f].dtype.kind in "iuf"]:
    a=z[k]; print(k,a.shape,a.dtype,'min',a.min(),'max',a.max(),'nnz',np.count_nonzero(a), 'absmean',np.abs(a.astype(np.float64)).mean())
print("non-numeric keys:",{f:str(z[f])[:300] for f in z.files if z[f].dtype.kind not in "iuf"})
w1=z['w1'].astype(np.int64); b1=z['b1'].astype(np.int64); w2=z['w2'].astype(np.int64)
print('w1 last row (pad) stats: min',w1[-1].min(),'max',w1[-1].max(),'nnz',np.count_nonzero(w1[-1]))
print('b1 == w1[-1]?',np.array_equal(b1,w1[-1]), ' b1 nnz',np.count_nonzero(b1))
# rows that are all zero (unreachable features e.g. pawns on rank1/8)
H=w1.shape[1]; nb=(w1.shape[0]-1)//768
zero_rows=[i for i in range(w1.shape[0]-1) if not w1[i].any()]
print('zero rows',len(zero_rows),'of',w1.shape[0]-1)
# pawn rows on 1st/8th rank
pr=[b*768+p*64+s for b in range(nb) for p in (0,6) for s in list(range(8))+list(range(56,64))]
print('pawn back-rank rows nonzero:',sum(1 for r in pr if w1[r].any()))
# king-on-wrong-bucket rows: own king feature (p=5) in bucket b must be on squares of region b
def region(sq): return 2*((sq//8)//2)+(sq%8)//4
bad=[(b,s) for b in range(nb) for s in range(64) if region(s)!=b and w1[b*768+5*64+s].any()]
print('own-king rows outside own bucket nonzero:',len(bad))
# headroom: worst-case acc magnitude with 32 features: pad + sum of 31 largest |w| per column (upper bound)
absw=np.abs(w1[:-1]); top=np.sort(absw,axis=0)[-32:].sum(0)+np.abs(w1[-1])
print('loose upper bound |acc| per neuron max',top.max(), '(int16 limit 32767)')
print('w2 per bucket: max|w|',np.abs(w2).max(),' bias entries',[int(w2[b*(2*H+1)+2*H]) for b in range(8)])
print('max |out sum| bound',(255*255*np.abs(w2).reshape(8,-1)[:,:2*H].sum(1)).max()+ 255*255*np.abs(w2).max(), 'int64 max 9.2e18')
print('b2',z['b2'])
