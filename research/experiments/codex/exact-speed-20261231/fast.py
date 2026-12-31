def tb_witness(board):
    """Return the first drawing move or a proven shortest nonzeroing win."""
    value = TB.probe_wdl(board)
    if value == 0:
        for move in board.generate_legal_moves():
            board.push(move)
            try:
                if TB.probe_wdl(board) == 0:
                    return move.uci()
            finally:
                board.pop()
        return None
    if value != 2:
        return None
    # On a single-sided DTZ table, probing the wrong side can expand every
    # legal move. Only try the shortcut with direct lookup on our side.
    direct = getattr(TB, "probe_dtz_table", None)
    if direct is None or direct(board, value)[1] < 0:
        return None
    target = TB.probe_dtz(board)
    if not 3 <= target <= 100:
        return None
    # A mate in one or a winning zeroing move would give root DTZ one.
    for move in board.generate_legal_moves():
        if board.is_zeroing(move):
            continue
        board.push(move)
        try:
            if TB.probe_wdl(board) != -2:
                continue
            # One nonzeroing reply that delays progress refutes this candidate.
            # A zeroing reply begins a different clock, so never compare across it.
            for reply in board.generate_legal_moves():
                if board.is_zeroing(reply):
                    continue
                board.push(reply)
                try:
                    if TB.probe_dtz(board) > target - 2:
                        break
                finally:
                    board.pop()
            else:
                if TB.probe_dtz(board) == 1 - target:
                    return move.uci()
        finally:
            board.pop()
    return None
