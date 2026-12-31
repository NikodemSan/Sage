"""One warm, single-core worker, two independent players and an external wall clock."""
import ctypes
import time
from build import ROOT, activate


def init(cores, ready, increment):
    global agent, chess, players, core, inc
    core = cores.get()
    activate(core)
    import agent
    import chess
    import zengine
    from build import verify, CORES
    if core == CORES[0]:
        verify(agent)
        exercise(agent.ENGINE)
    inc = increment
    original = zengine.budget
    zengine.budget = lambda ms, _fixed, ply: original(ms, inc, ply)
    agent.print = lambda *args, **kwargs: None
    players = (agent.ENGINE, zengine.Engine(str(agent.PATH)))
    assert agent.TB is not None
    for e in players:
        agent.ENGINE = e
        e.new_game()
        board = chess.Board()
        board.push_uci(agent.get_move(board.fen(), 3500))
        assert not e.last_info["fallback"]
    ready.wait(timeout=300)


def play(fen, white, base):
    board = chess.Board(fen)
    clock = [base, base]
    for e in players:
        e.new_game()
        e.sinfo[:] = 0
        e.killers[:] = 0
        e.ss[:] = 0
    votes = quiet = 0
    voters = [0, 0]
    log = []
    result, reason = 0, "limit"
    for _ in range(400):
        who = white if board.turn else 1 - white
        e = players[who]
        agent.ENGINE = e
        pos = board.fen()
        start = time.perf_counter_ns()
        move = agent.get_move(pos, int(clock[who]))
        us = (time.perf_counter_ns() - start + 999) // 1000
        clock[who] -= us / 1000
        info = e.last_info
        cp = info.get("score_cp")
        log.append([move, us, cp, info["depth"], info["stats"]["nodes"], int(info.get("fallback", False))])
        if clock[who] < 0:
            result, reason = 2 * who - 1, "time"
            break
        clock[who] += inc
        board.push_uci(move)
        if board.is_checkmate():
            result, reason = 1 - 2 * who, "mate"
            break
        if board.is_stalemate() or board.is_insufficient_material() or board.halfmove_clock >= 100 or board.is_repetition(3):
            reason = "rules"
            break
        # Both sides must agree. Forced moves and tablebase plies give no votes.
        if cp is None or info.get("forced_move") or info.get("fallback"):
            continue
        score = cp if who == 0 else -cp
        if abs(score) >= 800:
            if votes * score <= 0:
                voters = [0, 0]
            voters[who] += 1
            votes = 1 if score > 0 else -1
        else:
            votes = 0
            voters = [0, 0]
        if min(voters) >= 5:
            result, reason = (1 if votes > 0 else -1), "win"
            break
        quiet = quiet + 1 if board.fullmove_number >= 40 and abs(cp) <= 10 else 0
        if quiet >= 16:
            reason = "equal"
            break
    return dict(white=white, result=result, reason=reason, clock=[round(v, 3) for v in clock], log=log)


def pair(job):
    for e, mask in zip(players, job["masks"]):
        e._storage["switches"][0] = mask
    games = [play(job["fen"], white, job["base"]) for white in (job["first"], 1 - job["first"])]
    return dict(**job, core=core, games=games, score=sum(g["result"] for g in games) / 2)

def exercise(engine):
    from build import BOOK
    import json
    seen = []
    for mask in [0, 65535, 1]:
        totals = []
        for opening in json.loads(BOOK.read_bytes())['tune'][:6]:
            engine.new_game()
            engine.sinfo[:] = 0
            engine._storage["switches"][0] = mask
            move, score, dep = engine.search(opening["fen"], 1000000, 1000000, max_depth=10, allow_rescue=False)
            assert chess.Move.from_uci(move) in chess.Board(opening["fen"]).legal_moves
            totals.append((move, int(score), int(dep), int(engine.sinfo[0])))
        seen.append(totals)
    assert seen[0] == seen[2] and seen[0] != seen[1]
    engine._storage['switches'][0] = 0
    print("Smoke nodes", [sum(t[-1] for t in group) for group in seen], flush=True)
