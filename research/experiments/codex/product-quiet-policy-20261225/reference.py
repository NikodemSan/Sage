"""Independent Python/chess implementation of the policy table indices."""
from bisect import bisect_left
import chess

VALUES = (0,1,2,2,3,4,5)


def history(x):
    x = int(x)
    if x == 0:
        return 15
    i = 1+bisect_left([30,95,225,450,825,1400,2200,3300,4700,6400,8500,11100,14800,20500],abs(x))
    return 15+i if x>0 else 15-i


def square(x):
    return chess.square(x%10-1,x//10-2)


def risk(board, sq, colour, mover, ignore=None):
    enemy = board.attackers(not colour,sq)
    covered = any(q != ignore for q in board.attackers(colour,sq))
    if not enemy:
        return 0 if covered else 1
    if not covered:
        return 5
    v = min(VALUES[board.piece_type_at(z)] for z in enemy)
    return 2 if v>mover else 3 if v==mover else 4


def reference(row):
    v = row.tolist()
    colour = v[4] == 0
    board = chess.Board.empty()
    board.turn = colour
    for sq in chess.SQUARES:
        code = v[14+sq//16] >> (sq%16*4) & 15
        if code:
            board.set_piece_at(sq,chess.Piece((code-1)%6+1,code<=6))
    move = v[19]
    fr, to = square(move&127), square((move>>7)&127)
    castle = bool(move & (1<<19))
    p = board.piece_at(fr)
    assert p.color == colour and not board.piece_at(to)
    k = p.piece_type - 1
    own = VALUES[k+1]
    src = risk(board,fr,colour,own)
    dst = risk(board,to,colour,own,fr)
    # The model evaluates pressure from the moving piece only, keeping the
    # castling rook in place for this geometrical approximation.
    after = board.copy(stack=False)
    after.remove_piece_at(fr)
    after.set_piece_at(to,p)
    threat, saves = 0, 0
    for z in after.attacks(to):
        other = after.piece_at(z)
        if other is None:
            continue
        value = VALUES[other.piece_type]
        if other.color == colour:
            if value < 5 and board.is_attacked_by(not colour,z):
                saves = max(saves,1 if board.is_attacked_by(colour,z) else 2)
        elif value == 5:
            threat = 6
        elif not board.is_attacked_by(not colour,z):
            threat = max(threat,4 if value==1 else 5)
        else:
            threat = max(threat,3 if value>own else 2 if value==own else 1)
    priv = {90000000:1,89000000:2,88000000:3}.get(v[22],0)
    mid = history(sum(v[23:26]))
    def pos(s):
        file = chess.square_file(s)
        rank = chess.square_rank(s if colour else chess.square_mirror(s))
        return k*32 + rank*4 + min(file,7-file)
    dist = chess.square_distance(board.king(not colour),to)
    advance = chess.square_rank(to)-chess.square_rank(fr)
    if not colour:
        advance = -advance
    direction = 3 if castle else 1+int(advance>0)-int(advance<0)
    late = int(v[10]<=12)
    repeat = int(v[13]==v[20]*120+(move&127))
    return [priv, 4+history(v[23]), 35+history(v[24]), 66+history(v[25]), 97+mid,
            128+31*priv+mid, 252+pos(fr), 444+pos(to), 636+late*4+direction,
            644+6*k+src, 680+6*k+dst, 716+6*src+dst, 752+7*k+threat, 794+7*dst+threat,
            836+saves, 839+7*priv+threat, 867+dist, 875+6*k+min(5,dist),
            911+2*k+repeat, 923+14*late+7*int(src>=4)+threat]


def check(slot,x,f):
    if not len(x):
        return 0
    # Eight spread-out actions per nonempty file plus the first of a few rare moves.
    idx = set(range(0,len(x),max((len(x)+7)//8,1)))
    for cond in [(x[:,19] & (1<<19))!=0,x[:,26]==1,x[:,22]==88000000,x[:,22]==90000000]:
        if cond.any():
            idx.add(int(cond.argmax()))
    for i in sorted(idx):
        assert f[i].tolist()==reference(x[i]),(slot,i)
    return len(idx)
