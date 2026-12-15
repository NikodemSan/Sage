"""Compare direct cached-move validation with the pinned move generator."""

import random

import chess
import numpy

from bench import ROOT, pin, read, start_engine, write


SPECIAL_FENS = (
    chess.STARTING_FEN,
    "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
    "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1",
    "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2",
    "4k3/8/8/8/3Pp3/8/8/4K3 b - d3 0 2",
    "4r1k1/8/8/3pP3/8/8/8/4K3 w - d6 0 2",
    "4k2r/P5P1/8/8/8/8/1p6/R3K3 w - - 0 1",
    "r3k3/8/8/8/8/8/5p1p/R2K2NR b - - 0 1",
    "k3r3/8/8/8/8/8/4R3/4K3 w - - 0 1",
    "4k3/8/8/8/8/6r1/5B2/6K1 w - - 0 1",
)


def sample():
    seed = random.Random(121117)
    fens = set(SPECIAL_FENS)
    for case in read("fixed-cases.json") + read("timed-cases.json"):
        fens.add(case["fen"])
        prefix = case["prefix"]
        if prefix:
            fens.update(seed.sample(prefix, min(4, len(prefix))))
        board = chess.Board(case["fen"])
        for _ in range(8):
            moves = list(board.legal_moves)
            if not moves:
                break
            board.push(seed.choice(moves))
            fens.add(board.fen(en_passant="fen"))
    return sorted(fens)


def main():
    pin(0)
    start_engine("candidate")
    import zboard as z

    total_candidates = total_staged = total_illegal = special_moves = checked = 0
    board_fens = sample()
    mv = numpy.zeros(256, dtype=numpy.int32)
    for fen in board_fens:
        board = chess.Board(fen)
        assert board.is_valid(), (fen, board.status())
        bd, st, undo, hs = z.new_state()
        z.set_fen(bd, st, fen)
        checked += board.is_check()
        before_bd, before_st = bd.copy(), st.copy()
        hs[0] = z.compute_hash(bd, st)
        generated = set(map(int, mv[:z.gen_moves(bd, st, mv, False)]))
        special = z.M_PROMO | z.F_EP | z.F_CASTLE
        expected = {m for m in generated if not m & special}
        special_moves += len(generated) - len(expected)
        for m in generated - expected:
            assert not z.stageable_move(bd, st, m), (fen, m)
        for bad_move in (0, -1, 127 | 127 << 7, 127 | 25 << 7, 25 | 127 << 7, 1 << 21):
            assert not z.stageable_move(bd, st, bad_move), (fen, bad_move)
        found = set()
        for square in z.SQ120:
            piece = bd[square]
            if piece <= z.EMPTY or z.PIECE_COLOR[piece] != st[z.ST_SIDE]:
                continue
            for to in z.SQ120:
                for flag in (0, z.F_CAPTURE, z.F_DOUBLE, z.F_CAPTURE | z.F_DOUBLE):
                    m = int(square | (to << 7) | flag)
                    total_candidates += 1
                    if not z.stageable_move(bd, st, m):
                        continue
                    found.add(m)
                    total_staged += 1
                    expected_legal = chess.Move.from_uci(z.move_to_uci(m)) in board.legal_moves
                    legal = z.make_move(bd, st, undo, hs, m)
                    assert legal == expected_legal, (fen, m, legal)
                    if legal:
                        assert hs[1] == z.compute_hash(bd, st), (fen, m)
                        z.unmake_move(bd, st, undo, m)
                    else:
                        total_illegal += 1
                    assert numpy.array_equal(bd, before_bd) and numpy.array_equal(st, before_st), (fen, m)
        assert found == expected, (fen, found - expected, expected - found)
    result = dict(fens=len(board_fens), in_check_fens=checked, tried_encodings=total_candidates,
                  staged_pseudo_legal=total_staged, stopped_by_king_safety=total_illegal,
                  special_moves_routed_to_generator=special_moves)
    write("validation.json", result)
    print(result, flush=True)


if __name__ == "__main__":
    main()

