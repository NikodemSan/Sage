def queen_rook_move(board):
    """Prove a shortest tablebase win without evaluating every reply to every move."""
    if not (board.queens & board.occupied_co[board.turn]
            and board.rooks & board.occupied_co[not board.turn]):
        return None
    target = TB.probe_dtz(board)
    if not 3 <= target <= 100:
        return None
    for move in board.generate_legal_moves():
        if board.is_capture(move):
            continue
        board.push(move)
        try:
            if TB.probe_wdl(board) != -2:
                continue
            # Any defender reply delaying the next capture or mate beyond
            # the root distance refutes this candidate. Test that bound first.
            for reply in board.generate_legal_moves():
                board.push(reply)
                try:
                    if TB.probe_dtz(board) > target - 2:
                        break
                finally:
                    board.pop()
            else:
                # Only accept an exact witness, including the sign.
                if TB.probe_dtz(board) == 1 - target:
                    return move.uci()
        finally:
            board.pop()
    return None
