"""Verify the cached pawn correction key against a fresh board scan."""

import random

import chess
import numpy as np

from bench import pin, read, start_engine, write


FIXTURES = (
    chess.STARTING_FEN,
    "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
    "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1",
    "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
    "4k3/8/8/8/3Pp3/8/8/4K3 b - d3 0 1",
    "4r1k1/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
    "4k2r/P5P1/8/8/8/8/1p6/R3K2R w - - 0 1",
    "4k2r/P5P1/8/8/8/8/1p6/R3K2R b - - 0 1",
)


def sample():
    seed = random.Random(121218)
    positions = set(FIXTURES)
    for case in read("fixed-cases.json") + read("timed-cases.json"):
        positions.update(seed.sample(case["prefix"], min(4, len(case["prefix"]))))
        board = chess.Board(case["fen"])
        for _ in range(10):
            positions.add(board.fen(en_passant="fen"))
            if not board.legal_moves:
                break
            board.push(seed.choice(list(board.legal_moves)))
    return sorted(positions)


def main():
    pin(0)
    start_engine("candidate")
    import zboard as z
    from zsearch import pawn_key

    def check_key(bd, st):
        assert int(st[z.ST_PAWN_KEY]) == int(pawn_key(bd)) & z.PAWN_KEY_MASK

    categories = dict(legal=0, rejected=0, ep=0, promotion=0, castle=0, double_push=0, null=0, nested=0)
    positions = sample()
    moves = np.zeros(256, dtype=np.int32)
    nested_moves = np.zeros_like(moves)
    for fen in positions:
        board = chess.Board(fen)
        assert board.is_valid(), (fen, board.status())
        legal = {move.uci() for move in board.legal_moves}
        bd, st, undo, hs = z.new_state()
        z.set_fen(bd, st, fen)
        hs[0] = z.compute_hash(bd, st)
        check_key(bd, st)
        before_board, before_state = bd.copy(), st.copy()
        seen = set()
        for move in moves[:z.gen_moves(bd, st, moves, False)]:
            if z.make_move(bd, st, undo, hs, move):
                seen.add(z.move_to_uci(int(move)))
                categories["legal"] += 1
                for label, mask in (("ep", z.F_EP), ("promotion", z.M_PROMO), ("castle", z.F_CASTLE),
                                    ("double_push", z.F_DOUBLE)):
                    categories[label] += bool(move & mask)
                check_key(bd, st)
                assert hs[1] == z.compute_hash(bd, st), fen
                child_board, child_state = bd.copy(), st.copy()
                for reply in nested_moves[:z.gen_moves(bd, st, nested_moves, False)]:
                    if z.make_move(bd, st, undo, hs, reply):
                        check_key(bd, st)
                        assert hs[2] == z.compute_hash(bd, st), fen
                        z.unmake_move(bd, st, undo, reply)
                        categories["nested"] += 1
                        break
                assert np.array_equal(child_board, bd) and np.array_equal(child_state, st), fen
                z.unmake_move(bd, st, undo, move)
            else:
                categories["rejected"] += 1
            assert np.array_equal(before_board, bd) and np.array_equal(before_state, st), fen
        assert seen == legal, (fen, seen ^ legal)
        if not board.is_check():
            z.make_null(bd, st, undo, hs)
            check_key(bd, st)
            z.unmake_null(st, undo)
            assert np.array_equal(before_board, bd) and np.array_equal(before_state, st), fen
            categories["null"] += 1
    assert all(categories.values())
    result = dict(fens=len(positions), **categories)
    write("validation.json", result)
    print(result, flush=True)


if __name__ == "__main__":
    main()
