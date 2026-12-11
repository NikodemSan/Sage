import os,sys,time
D=sys.argv[1]; sys.path.insert(0,D)
sys.path.insert(1,os.path.dirname(os.path.abspath(__file__)))
import numpy as np, chess, random
import zengine, zeval as ze, zboard as zb
assert ze.__file__.startswith(D), ze.__file__
from common import random_positions
E=zengine.Engine(os.path.join(D,'weights.npz'))
special=['r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1',
 'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1',
 'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R b KQkq - 0 1',
 'rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3',
 '8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1',
 'n1n5/PPPk4/8/8/8/8/4Kppp/5N1N b - - 0 1',
 'n1n5/PPPk4/8/8/8/8/4Kppp/5N1N w - - 0 1',
 'r1b1k2r/1P4P1/8/8/8/8/1p4p1/R1B1K2R w KQkq - 0 1',
 '8/2k5/8/3p4/3P4/8/5K2/8 w - - 0 1',
 '8/8/8/3k4/8/8/3K4/3Q4 w - - 0 1',
 '4k3/8/8/2pPp3/8/8/8/4K3 w - c6 0 2',
 '8/5k2/8/8/8/2K5/1p6/8 b - - 0 1',
 'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1',
 '2r3k1/1P6/8/8/8/8/6p1/1K3R2 b - - 0 1',
]
pos=[b.fen() for b in random_positions(int(sys.argv[2]) if len(sys.argv)>2 else 60,seed=11,maxply=160,capture_bias=0.35)]
t=time.time(); bad_positions=[]
for i,fen in enumerate(special+pos):
    E.new_game()
    before=int(E.st[15])
    try:
        E.search(fen,600000,600000,max_depth=int(sys.argv[3]) if len(sys.argv)>3 else 6)
    except Exception as ex:
        print('EXCEPTION',fen,ex); bad_positions.append(fen)
    if int(E.st[15])!=before: bad_positions.append(fen); print('MISMATCH in',fen,int(E.st[15])-before)
    if time.time()-t>150: print('time cap after',i+1,'positions'); break
lbl=['ep','castle','promo','capture-promo','underpromo','king-bucket-cross','evals-checked','eval-mismatches']
print({l:int(E.st[8+k]) for k,l in enumerate(lbl)}, 'elapsed',round(time.time()-t,1))
