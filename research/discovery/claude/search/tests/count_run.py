import sys
from common import *
E,*_ = load(sys.argv[1]); D=int(sys.argv[2])
import numpy as np
tot = np.zeros(32, np.int64)
for f in BENCH:
    fixed_depth(E,f,D); tot += E.sinfo
names = {0:'nodes(all)',11:'q nodes',12:'q has_legal calls',24:'  of which incheck',13:'q no-legal (mate/stalemate)',14:'q evals',25:'q standpat cutoffs',
 21:'q make_move',15:'nm evals',16:'RFP returns (has_legal)',17:'NM tries',19:'nm gen_moves',22:'nm moves generated',20:'nm make_move',23:'TT exact cutoffs',18:'q dead-material checks',26:'q delta/SEE discards (make+check test)',27:'nm move loops w/o TT move',28:'LMP prunes',29:'futility prunes',30:'null-move cutoffs'}
for k,v in names.items(): print(f'{v:32s} {tot[k]:10d}')
