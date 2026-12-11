import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import zengine, zsearch as zs
E=zengine.Engine(os.path.join(ROOT,'weights.npz'))
def sethalf(fen,h): p=fen.split(); p[4]=str(h); return ' '.join(p)
fens=sys.argv[2:]; D=int(sys.argv[1])
for fen in fens:
    out=[]
    for h in [int(x) for x in os.environ.get("HALVES","0,90").split(",")]:
        E.new_game(); m,s,d=E.search(sethalf(fen,h),1e6,1e6,max_depth=D)
        pv=zs.find_pv(E.bd,E.st,E.undo,E.hs,E.tt_key,E.tt_data,max_len=5)
        out.append(f'h{h}:{m}({s}) pv={" ".join(pv)}')
    print(fen,' | '.join(out))
