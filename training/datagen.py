"""Stockfish-labelled position generator (self-play from randomised openings).

Usage:  python datagen.py [--workers 9] [--nodes 6000] [--shard 50000]
Resumable: every run appends new shards (named by run id) under data/shards/.
Stop: SIGTERM/SIGINT or `touch data/STOP` (workers finish the current game, flush, exit).

Shard (npz, uncompressed): pieces uint16[N,32] (sl_spec encoding: (colour*6+type)*64+sq,
colour 0=white; type P,N,B,R,Q,K; padded with 768), stm uint8 (0 white), kings uint8[N,2]
(white king sq, black king sq, absolute), score int16 (stm-relative cp), result int8 (stm-relative -1/0/1),
ply uint16.
"""
import argparse, os, sys, time, random, signal, subprocess, multiprocessing as mp
import numpy as np
import chess

HERE = os.path.dirname(os.path.abspath(__file__))
SHARDS = os.path.join(HERE, 'data', 'shards')
STOPFILE = os.path.join(HERE, 'data', 'STOP')
SF = '/opt/homebrew/bin/stockfish'
PAD = 768
SCORE_LIM = 3000


class SF_Proc:
    def __init__(self):
        self.p = subprocess.Popen([SF], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.send('uci'); self.wait('uciok')
        self.send('setoption name Threads value 1')
        self.send('setoption name Hash value 16')
        self.send('isready'); self.wait('readyok')

    def send(self, s):
        self.p.stdin.write(s + '\n'); self.p.stdin.flush()

    def wait(self, tok):
        for line in self.p.stdout:
            if line.startswith(tok):
                return line
        raise RuntimeError('stockfish died')

    def newgame(self):
        self.send('ucinewgame'); self.send('isready'); self.wait('readyok')

    def search(self, moves_uci, nodes):
        """returns (bestmove_uci, kind, value) kind in 'cp','mate',None; stm-relative."""
        self.send('position startpos' + (' moves ' + ' '.join(moves_uci) if moves_uci else ''))
        self.send('go nodes %d' % nodes)
        score = None
        for line in self.p.stdout:
            if line.startswith('info') and ' score ' in line and 'lowerbound' not in line and 'upperbound' not in line:
                t = line.split()
                i = t.index('score')
                score = (t[i + 1], int(t[i + 2]))
            elif line.startswith('bestmove'):
                bm = line.split()[1]
                return bm, score
        raise RuntimeError('stockfish died')

    def close(self):
        try:
            self.send('quit'); self.p.wait(timeout=2)
        except Exception:
            self.p.kill()


def encode(board):
    """returns (pieces[32] uint16, kings(2))"""
    pcs = []
    for sq, pc in board.piece_map().items():
        pcs.append(((0 if pc.color else 1) * 6 + pc.piece_type - 1) * 64 + sq)
    pcs.sort()
    arr = np.full(32, PAD, np.uint16)
    arr[:len(pcs)] = pcs
    return arr, (board.king(True), board.king(False))


def play_game(sf, rng, nodes, buf):
    board = chess.Board()
    moves = []
    # --- random opening
    nrand = rng.choice([6, 7, 8, 8, 9, 10, 10, 11, 12, 12, 14])
    for _ in range(nrand):
        lm = list(board.legal_moves)
        if not lm:
            return 0
        m = rng.choice(lm)
        board.push(m); moves.append(m.uci())
    if board.is_game_over():
        return 0
    sf.newgame()
    cand = []          # (pieces, king_w, king_b, stm, score, ply)
    resign_cnt = 0; draw_cnt = 0
    result = None      # white-relative: 1,0,-1
    first = True
    ply = len(moves)
    while True:
        if board.is_checkmate():
            result = -1 if board.turn else 1; break
        if (board.is_stalemate() or board.is_insufficient_material() or board.halfmove_clock >= 100
                or board.is_repetition(3) or ply >= 320):
            result = 0; break
        bm, sc = sf.search(moves, nodes)
        if sc is None or bm in ('(none)', '0000'):
            result = 0; break
        mv = chess.Move.from_uci(bm)
        kind, val = sc
        if kind == 'mate':
            cp = None
            if val == 0:
                result = 0; break
            resign_cnt += 1
        else:
            cp = val
        if first:
            first = False
            if cp is None or abs(cp) > 350:
                return 0   # unbalanced random opening, discard game
        # adjudication
        if cp is not None:
            if abs(cp) >= 2000:
                resign_cnt += 1
            else:
                resign_cnt = 0
            if abs(cp) <= 6 and ply >= 90:
                draw_cnt += 1
            else:
                draw_cnt = 0
        if resign_cnt >= 4:
            sgn = 1 if (val > 0) else -1
            result = sgn if board.turn else -sgn; break
        if draw_cnt >= 14:
            result = 0; break
        # record
        if (cp is not None and abs(cp) <= SCORE_LIM and not board.is_check()
                and not board.is_capture(mv) and mv.promotion is None):
            pcs, kg = encode(board)
            cand.append((pcs, kg[0], kg[1], 0 if board.turn else 1, cp, ply))
        # choose move (small chance of random move for diversity)
        if ply < 60 and rng.random() < 0.01:
            mv = rng.choice(list(board.legal_moves))
        board.push(mv); moves.append(mv.uci()); ply += 1
    for pcs, kw, kb, stm, cp, pl in cand:
        res = result if stm == 0 else -result
        buf.append((pcs, kw, kb, stm, cp, res, pl))
    return len(cand)


def flush(buf, wid, run, idx):
    n = len(buf)
    pcs = np.stack([b[0] for b in buf]).astype(np.uint16)
    kings = np.array([[b[1], b[2]] for b in buf], np.uint8)
    stm = np.array([b[3] for b in buf], np.uint8)
    score = np.array([b[4] for b in buf], np.int16)
    res = np.array([b[5] for b in buf], np.int8)
    ply = np.array([b[6] for b in buf], np.uint16)
    name = 'r%s_w%02d_%05d' % (run, wid, idx)
    tmp = os.path.join(SHARDS, name + '.tmp.npz')
    np.savez(tmp, pieces=pcs, stm=stm, kings=kings, score=score, result=res, ply=ply)
    os.replace(tmp, os.path.join(SHARDS, name + '.npz'))
    return n


def worker(wid, run, nodes, shard_size, counter, games, stop, gen):
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    rng = random.Random(int.from_bytes(os.urandom(8), 'little'))
    sf = SF_Proc()
    buf = []; idx = 0
    try:
        while not stop.is_set() and not os.path.exists(STOPFILE):
            n = play_game(sf, rng, nodes, buf)
            with games.get_lock():
                games.value += 1
            with gen.get_lock():
                gen.value += n
            if len(buf) >= shard_size:
                k = flush(buf, wid, run, idx); idx += 1
                with counter.get_lock():
                    counter.value += k
                buf = []
    finally:
        if buf:
            k = flush(buf, wid, run, idx)
            with counter.get_lock():
                counter.value += k
        sf.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=9)
    ap.add_argument('--nodes', type=int, default=6000)
    ap.add_argument('--shard', type=int, default=50000)
    ap.add_argument('--max_positions', type=int, default=0)
    a = ap.parse_args()
    assert a.workers <= 9, 'limited to 9 workers'
    os.makedirs(SHARDS, exist_ok=True)
    if os.path.exists(STOPFILE):
        os.remove(STOPFILE)
    run = time.strftime('%m%d%H%M%S')
    stop = mp.Event()
    counter = mp.Value('q', 0); games = mp.Value('q', 0); gen = mp.Value('q', 0)
    def handler(sig, frm):
        stop.set()
    signal.signal(signal.SIGTERM, handler); signal.signal(signal.SIGINT, handler)
    procs = [mp.Process(target=worker, args=(w, run, a.nodes, a.shard, counter, games, stop, gen)) for w in range(a.workers)]
    for p in procs: p.start()
    t0 = time.time()
    print('[datagen] run=%s pid=%d workers=%d nodes=%d' % (run, os.getpid(), a.workers, a.nodes), flush=True)
    last = (t0, 0)
    while any(p.is_alive() for p in procs):
        time.sleep(60)
        now = time.time(); c = gen.value
        nsh = len([f for f in os.listdir(SHARDS) if f.endswith('.npz') and '.tmp' not in f])
        print('[datagen] %s elapsed=%.0fs games=%d generated_this_run=%d flushed=%d (%.0f pos/s overall, %.0f pos/s last min) shards_total=%d'
              % (time.strftime('%H:%M:%S'), now - t0, games.value, c, counter.value, c / (now - t0), (c - last[1]) / (now - last[0]), nsh), flush=True)
        last = (now, c)
        if a.max_positions and c >= a.max_positions:
            stop.set()
    print('[datagen] done', flush=True)


if __name__ == '__main__':
    main()
