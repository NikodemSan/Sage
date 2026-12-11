import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import zengine, zeval as ze
E=zengine.Engine(os.path.join(ROOT,'weights.npz'))
def ev(fen):
    E.game_hashes=[]; E.set_position(fen)
    return int(ze.evaluate(E.bd,E.st,E.mode,E.tbl_mg,E.tbl_eg,E.acc,0,E.w1,E.w2,E.b2))
pos=random_positions(1000,seed=21,maxply=200,capture_bias=0.4)
import collections
for half in (0,37,99):
    diffs=collections.Counter(); ex=None
    for b in pos:
        b=b.copy(); b.halfmove_clock=half
        a=ev(b.fen()); m=b.mirror(); m.halfmove_clock=half; c=ev(m.fen())
        diffs[a-c]+=1
        if a!=c and (ex is None or abs(a-c)>abs(ex[1]-ex[2])): ex=(b.fen(),a,c)
    print('half',half,'eval(pos)-eval(mirror) histogram',dict(sorted(diffs.items())),'example',ex)
# where floors matter: demonstrate with python ints
for r in (-301,301):
    print(r,'-> material scale (208+30)//256:',r*(238)//256,' fade half=50:', r-r*50//212)
