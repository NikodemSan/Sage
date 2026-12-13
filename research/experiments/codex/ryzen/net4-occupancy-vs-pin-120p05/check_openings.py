import chess
from openings import LINES
for name, san in LINES:
    board = chess.Board()
    for move in san.split():
        try:
            board.push_san(move)
        except ValueError as error:
            print(name, board.ply(), error)
            break
    else:
        assert board.is_valid() and board.ply() == 16
