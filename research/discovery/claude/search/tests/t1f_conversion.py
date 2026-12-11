"""Play out basic won endings: attacker = engine with time budget, defender = 2nd engine at fixed depth."""
import sys, random, time
from common import *
from randpos import rand_pos
import chess
E, zengine, zs, zb, ze = load(None)
Dfd = zengine.Engine(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'weights.npz'))
rng=random.Random(5)
soft,hard=float(sys.argv[1]),float(sys.argv[2])
cfg=[(('Q',),int(sys.argv[3]) if len(sys.argv)>3 else 12),(('R',),12),(('B','B'),6),(('B','N'),4)][:int(sys.argv[4]) if len(sys.argv)>4 else 4]
for white,n in cfg:
    res=[]
    for g in range(n):
        while True:
            b=rand_pos(rng, white, (), side=True)
            if 'B' in white and white.count('B')==2:
                bs=[s for s in b.pieces(chess.BISHOP,True)]
                if (chess.square_file(bs[0])+chess.square_rank(bs[0]))%2==(chess.square_file(bs[1])+chess.square_rank(bs[1]))%2: continue
            break
        E.new_game(); Dfd.new_game(); start=b.fen(); plies=0; log=[]
        while not b.is_game_over(claim_draw=True) and plies<300:
            if b.turn:
                mv,sc_,d_=E.search(b.fen(),soft,hard); E.push_own_move(E.last_move); log.append(f'{mv}({sc_},d{d_},ar={int(E.last_info["anti_repeat"]["triggered"])})')
            else:
                mv,_,_=Dfd.search(b.fen(),1e9,1e9,max_depth=6); Dfd.push_own_move(Dfd.last_move); log.append(mv)
            b.push_uci(mv); plies+=1
        o=b.outcome(claim_draw=True)
        r='MATE' if (o and o.winner) else ('DRAW:'+(o.termination.name if o else 'maxply'))
        res.append((r,(plies+1)//2))
        if r!='MATE': print('  FAIL', ''.join(white), start, r, 'moves', (plies+1)//2, flush=True); print('   ', ' '.join(log[-40:]))
    mates=[m for r,m in res if r=='MATE']
    print(f'K{"".join(white)}vK: {len(mates)}/{n} mated; moves to mate: {sorted(mates)}', flush=True)
