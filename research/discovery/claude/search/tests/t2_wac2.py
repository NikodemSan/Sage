from common import *
E, zengine, zs, zb, ze = load(None)
E.new_game()
fen="8/7p/5k2/5p2/p1p2P2/Pr1pPK2/1P1R3P/8 b - - 0 1"
import time; t=time.perf_counter()
mv,sc,d=E.search(fen,60000,90000,max_depth=24)
for it in E.last_info['iterations']: print(it)
