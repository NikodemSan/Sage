from common import *
import chess
E, zengine, zs, zb, ze = load(None)
cases = ['8/8/8/4k3/8/8/2B5/4K3 w - - 0 1',      # KB v K
         '8/8/8/4k3/8/8/2N5/4K3 w - - 0 1',      # KN v K
         '8/8/2b5/4k3/8/3B4/8/4K3 w - - 0 1',    # KB v KB same colour (c6,d3 light)
         '8/8/2b5/4k3/8/8/3B4/4K3 w - - 0 1',    # KB v KB opposite colours
         '8/8/8/4k3/8/8/2BB4/4K3 w - - 0 1',     # KBB opposite colours -> not dead
         '8/8/2n5/4k3/8/8/2B5/4K3 w - - 0 1',    # KB v KN
         '7k/8/6K1/8/8/8/8/1N6 w - - 0 1',       # KN v K, king in corner
         ]
for f in cases:
    b=chess.Board(f)
    E.new_game()
    mv,sc,d = E.search(f, 1e9, 1e9, max_depth=10)
    legal0 = None
    print(f'{f:45s} insuff(py-chess)={b.is_insufficient_material()!s:5s} move={mv} score={sc} depth={d} nodes={int(E.sinfo[0])} rootbest={int(E.sinfo[zs.SI_ROOT_BEST])}')
