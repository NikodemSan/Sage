import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import zengine, zsearch as zs
E=zengine.Engine(os.path.join(ROOT,'weights.npz'))
def sethalf(fen,h): p=fen.split(); p[4]=str(h); return ' '.join(p)
for fen in ['5b2/3p4/6p1/4kp2/2P5/4K2R/4N1B1/8 w - - 0 30','5b2/6k1/2r5/8/4n3/5K2/8/8 w - - 0 46','8/1p5k/3B4/5R2/b4P2/1P4PP/R7/4K1N1 b - - 0 33']:
    for h in (0,60,80,90):
        E.new_game(); m,s,d=E.search(sethalf(fen,h),1e6,1e6,max_depth=12)
        pv=zs.find_pv(E.bd,E.st,E.undo,E.hs,E.tt_key,E.tt_data,max_len=6)
        print(f'half={h:2d} d{d} best={m} score={s} pv={" ".join(pv)}  [{fen}]')
