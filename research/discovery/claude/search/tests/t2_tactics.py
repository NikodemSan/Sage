import sys, time
from common import *
import chess
E, zengine, zs, zb, ze = load(None)
WAC = [
 ("2rr3k/pp3pp1/1nnqbN1p/3pN3/2pP4/2P3Q1/PPB4P/R4RK1 w - - 0 1", "Qg6"),
 ("8/7p/5k2/5p2/p1p2P2/Pr1pPK2/1P1R3P/8 b - - 0 1", "Rxb2"),
 ("5rk1/1ppb3p/p1pb4/6q1/3P1p1r/2P1R2P/PP1BQ1P1/5RKN w - - 0 1", "Rg3"),
 ("r1bq2rk/pp3pbp/2p1p1pQ/7P/3P4/2PB1N2/PP3PPR/2KR4 w - - 0 1", "Qxh7+"),
 ("5k2/6pp/p1qN4/1p1p4/3P4/2PKP2Q/PP3r2/3R4 b - - 0 1", "Qc4+"),
 ("7k/p7/1R5K/6r1/6p1/6P1/8/8 w - - 0 1", "Rb7"),
 ("rnbqkb1r/pppp1ppp/8/4P3/6n1/7P/PPPNPPP1/R1BQKBNR b KQkq - 0 1", "Ne3"),
 ("r4q1k/p2bR1rp/2p2Q1N/5p2/5p2/2P5/PP3PPP/R5K1 w - - 0 1", "Rf7"),
 ("3q1rk1/p4pp1/2pb3p/3p4/6Pr/1PNQ4/P1PB1PP1/4RRK1 b - - 0 1", "Bh2+"),
 ("2br2k1/2q3rn/p2NppQ1/2p1P3/Pp5R/4P3/1P3PPP/3R2K1 w - - 0 1", "Rxh7"),
]
D=int(sys.argv[1]) if len(sys.argv)>1 else 12
solved=0
for fen,san in WAC:
    b=chess.Board(fen); bm=b.parse_san(san).uci()
    E.new_game()
    mv,sc,d=E.search(fen,1e9,1e9,max_depth=D)
    its=E.last_info['iterations']
    first=None
    for it in its:
        if it['move']==bm and first is None: first=it
        if it['move']!=bm: first=None
    ok = mv==bm; solved+=ok
    print(f'{"OK  " if ok else "FAIL"} bm={san:6s}({bm}) got={mv} score={sc} ' + (f'stable from d{first["depth"]} nodes={first["nodes"]} ms={first["ms"]:.0f}' if first else ''), flush=True)
print(f'solved {solved}/{len(WAC)} at fixed depth {D}')
