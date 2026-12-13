"""Compare move order and validate all incremental board state on the shared fixtures."""

import argparse
import hashlib
import json

import chess
import numpy as np

from bench import pin, read, start_engine, write
from validate import sample


def main(arm):
    pin(0)
    start_engine(arm)
    import zboard as z
    from zsearch import pawn_key

    def check_state(bd, st):
        assert int(st[z.ST_PAWN_KEY]) == int(pawn_key(bd)) & z.PAWN_KEY_MASK
        if arm == "candidate":
            expected = [0, 0, 0, 0]
            for square, mailbox_square in enumerate(z.SQ120):
                piece = bd[mailbox_square]
                if piece:
                    word = 2 * int(piece >= z.BP) + (square >> 5)
                    expected[word] |= 1 << (square & 31)
            assert list(st[z.ST_OCCUPANCY:z.ST_OCCUPANCY + 4].view(np.uint32)) == expected

    counts = dict(legal=0, rejected=0, ep=0, promotion=0,
                  castle=0, double_push=0, null=0, nested=0, ordered_lists=0)
    order_digests = {}
    root_moves = np.empty(256, dtype=np.int32)
    child_moves = np.empty_like(root_moves)
    captures = np.empty_like(root_moves)

    for fen in sample():
        digest = hashlib.sha256()
        board = chess.Board(fen)
        assert board.is_valid(), (fen, board.status())
        expected_legal = {move.uci() for move in board.legal_moves}
        bd, st, undo, hs = z.new_state()
        z.set_fen(bd, st, fen)
        hs[0] = z.compute_hash(bd, st)
        check_state(bd, st)
        before_board, before_state = bd.copy(), st.copy()

        def generated(full):
            for captures_only, destination in ((True, captures), (False, full)):
                count = z.gen_moves(bd, st, destination, captures_only)
                digest.update(count.to_bytes(2, "little"))
                digest.update(destination[:count].tobytes())
                counts["ordered_lists"] += 1
            return full[:count]

        seen = set()
        for move in generated(root_moves):
            if z.make_move(bd, st, undo, hs, move):
                seen.add(z.move_to_uci(int(move)))
                counts["legal"] += 1
                for label, flag in (("ep", z.F_EP), ("promotion", z.M_PROMO),
                                    ("castle", z.F_CASTLE), ("double_push", z.F_DOUBLE)):
                    counts[label] += bool(move & flag)
                check_state(bd, st)
                assert hs[1] == z.compute_hash(bd, st), fen
                child_board, child_state = bd.copy(), st.copy()
                for reply in generated(child_moves):
                    if z.make_move(bd, st, undo, hs, reply):
                        check_state(bd, st)
                        assert hs[2] == z.compute_hash(bd, st), fen
                        z.unmake_move(bd, st, undo, reply)
                        counts["nested"] += 1
                        break
                assert np.array_equal(child_board, bd) and np.array_equal(child_state, st), fen
                z.unmake_move(bd, st, undo, move)
            else:
                counts["rejected"] += 1
            assert np.array_equal(before_board, bd) and np.array_equal(before_state, st), fen
        assert seen == expected_legal, (fen, seen ^ expected_legal)
        if not board.is_check():
            z.make_null(bd, st, undo, hs)
            check_state(bd, st)
            generated(child_moves)
            z.unmake_null(st, undo)
            assert np.array_equal(before_board, bd) and np.array_equal(before_state, st), fen
            counts["null"] += 1
        order_digests[fen] = digest.hexdigest()

    assert all(counts.values())
    write(f"raw/validation-{arm}.json", dict(counts=counts, order_digests=order_digests))
    print(json.dumps(dict(arm=arm, fens=len(order_digests), **counts)), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arm", choices=("pin", "candidate", "compare"))
    arm = parser.parse_args().arm
    if arm == "compare":
        pin_result = read("raw/validation-pin.json")
        candidate_result = read("raw/validation-candidate.json")
        assert candidate_result == pin_result, [
            fen for fen, digest in pin_result["order_digests"].items()
            if candidate_result["order_digests"].get(fen) != digest
        ]
        print("Exact ordered lists for both modes and both arms", flush=True)
    else:
        main(arm)
