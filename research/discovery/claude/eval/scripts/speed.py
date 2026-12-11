import os,sys,time
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import zengine
E=zengine.Engine(os.path.join(ROOT,'weights.npz'))
for fen in ['8/8/8/4k3/8/8/8/KBN5 w - - 0 1','8/8/8/4k3/8/8/8/K2Q4 w - - 0 1','8/8/3k4/8/8/2r5/8/K2Q4 w - - 0 1','r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3']:
    E.new_game()
    for d in (8,10,12):
        t=time.time(); m,s,dd=E.search(fen,1e6,1e6,max_depth=d); dt=time.time()-t
        print(fen.split()[0],d,m,s,int(E.sinfo[0]),f'{dt*1000:.0f}ms',f'{E.sinfo[0]/dt/1000:.0f}knps')
