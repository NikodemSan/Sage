from common import *
E, zengine, zs, zb, ze = load(None)
E.new_game()
for f in BENCH[:7]:
    E.history[:]=0
    E.search(f,1e9,1e9,max_depth=16)
    h=E.history
    print(f'{f[:40]:40s} nodes={int(E.sinfo[0]):8d} history min={h.min():8d} max={h.max():8d}  #<-100000={(h<-100000).sum()}')
