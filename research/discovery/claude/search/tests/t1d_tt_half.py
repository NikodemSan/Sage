"""Eval fades with halfmove clock but the TT key ignores it: measure contamination."""
from common import *
E, zengine, zs, zb, ze = load(None)
base='6k1/5ppp/8/8/3R4/8/5PPP/6K1 w - - {h} 40'
base2='2r3k1/pp3ppp/4p3/3pP3/1P1P4/P2R2P1/5P1P/6K1 w - - {h} 30'
for B in (base, base2):
    for h in (0,60,90):
        E.new_game(); _,s_fresh,_=E.search(B.format(h=h),1e9,1e9,max_depth=11)
        # now search with h, after the TT was filled by the h=0 search
        E.new_game(); E.search(B.format(h=0),1e9,1e9,max_depth=11)
        E.game_hashes=[]
        _,s_cont,_=E.search(B.format(h=h),1e9,1e9,max_depth=11)
        print(f'{B.format(h=h):55s} fresh score={s_fresh:5d}  score with TT filled at half=0: {s_cont:5d}')
# static eval vs half
import numpy as np
for h in (0,30,60,90,99):
    E.set_position(base2.format(h=h)); E.st[zb.ST_PLY]=0
    print('half',h,'static eval',ze.evaluate(E.bd,E.st,E.mode,E.tbl_mg,E.tbl_eg,E.acc,0,E.w1,E.w2,E.b2))
