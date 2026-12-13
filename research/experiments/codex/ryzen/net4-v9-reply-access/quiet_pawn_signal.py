"""Count one visible signal suggested by the Alapin reduction ablation."""
from collections import Counter
from pathlib import Path

from scout import ARCHIVES, CPUS, ROOT, chess, games, read, sha, write


def pawn_threats(board, moved):
    piece = board.piece_at(moved)
    if piece is None or piece.piece_type in (chess.PAWN,chess.KING):
        return []
    return [m.uci() for m in board.legal_moves
            if board.piece_type_at(m.from_square)==chess.PAWN and not m.promotion and not board.is_capture(m)
            and moved in chess.SquareSet(chess.BB_PAWN_ATTACKS[board.turn][m.to_square]) and not board.gives_check(m)]


def run():
    cases = read(ROOT/'cases.json')['cases']
    plan = read(ROOT/'plan.json')
    observed = []
    for lane in range(len(CPUS)):
        src=read(ROOT/'raw'/f'scout-{lane}.json')
        assert src['plan']==sha(ROOT/'plan.json')
        observed.extend(src['games'])
    archives={a:games(a) for a in ARCHIVES}
    for sub in observed:
        game=archives[sub['archive']][sub['round']]
        board=chess.Board(game['fen'])
        targets={r['ply'] for r in sub['scored']}
        for row in game['moves']:
            move=board.push_uci(row['response']['move'])
            if row['ply'] in targets:
                threats=pawn_threats(board,move.to_square)
                rowkey='control' if sub['control'] else 'loss'
                observed_point=(rowkey,sub['archive'],sub['round'],row['ply'],move.uci(),threats)
                totals[(rowkey,len(threats))]+=1
                points.append(observed_point)
    tests=[]
    for i,c in enumerate(cases):
        board=chess.Board(c['fen']); played=board.push_uci(c['logged']['response']['move'])
        refs=[c['grades'][str(d)]['played']['pv'][1:2] for d in (20,22)]
        threat=pawn_threats(board,played.to_square)
        matching=bool(refs[1] and refs[0]==refs[1] and refs[1][0] in threat)
        tests.append(dict(id=i,archive=c['archive'],round=c['round'],threats=threat,agreement=matching))
    counts=[dict(group=kind,number_of_replies=n,decisions=total) for (kind,n),total in sorted(totals.items())]
    write(ROOT/'quiet-pawn-signal.json',dict(harness=sha(Path(__file__)),scout=sha(ROOT/'plan.json'),case_set=sha(ROOT/'cases.json'),
          counts=counts,case_comparisons=tests,points=points))
    print(counts)
    print([r for r in tests if r['threats'] or r['agreement']])


totals=Counter()
points=[]
if __name__=='__main__':
    run()
