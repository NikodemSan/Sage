"""Convert lichess_db_eval.jsonl.zst (CC0 Stockfish evals) to shards (src=1, no game result).
python lichess_convert.py [--max_pos N] [--keep 0.25] [--procs 2] [--skip_lines K]
Top-PV eval of the highest-depth entry; drops mate scores, |cp|>3000, in-check positions and positions where the
PV's first move is a capture/promotion (same quiet filter as datagen).  Progress -> data/lichess_eval/progress.json
(resume by re-running; it skips the lines already consumed).  Reads the (possibly still downloading) .zst."""
import argparse, json, os, subprocess, sys, time, random
import numpy as np, chess
import multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'data', 'lichess_eval', 'lichess_db_eval.jsonl.zst')
PROG = os.path.join(HERE, 'data', 'lichess_eval', 'progress.json')
OUT = os.path.join(HERE, 'data', 'shards')
PAD = 768; LIM = 3000
WHITE_REL = None  # set by --white_relative


def conv(lines, white_rel=False, keep=1.0, seed=0):
    rng = random.Random(seed)
    rows = []
    for ln in lines:
        if keep < 1.0 and rng.random() > keep: continue
        try:
            r = json.loads(ln)
            ev = max(r['evals'], key=lambda e: e['depth'])
            pv = ev['pvs'][0]
            if 'cp' not in pv: continue
            cp = pv['cp']
            if abs(cp) > LIM: continue
            b = chess.Board(r['fen'] + ' 0 1')
            if b.is_check(): continue
            mv = chess.Move.from_uci(pv['line'].split()[0])
            if mv.promotion or b.is_capture(mv): continue
            if white_rel and not b.turn: cp = -cp
            pcs = sorted(((0 if p.color else 1) * 6 + p.piece_type - 1) * 64 + sq for sq, p in b.piece_map().items())
            if len(pcs) > 32: continue
            arr = np.full(32, PAD, np.uint16); arr[:len(pcs)] = pcs
            rows.append((arr, b.king(True), b.king(False), 0 if b.turn else 1, cp))
        except Exception:
            continue
    return rows


def _work(a):
    return conv(*a)


def flush(rows, idx):
    n = len(rows)
    name = 'lichess_%06d_%d' % (idx, int(time.time()))
    tmp = os.path.join(OUT, name + '.tmp.npz')
    np.savez(tmp, pieces=np.stack([r[0] for r in rows]), kings=np.array([[r[1], r[2]] for r in rows], np.uint8),
             stm=np.array([r[3] for r in rows], np.uint8), score=np.array([r[4] for r in rows], np.int16),
             result=np.zeros(n, np.int8), ply=np.zeros(n, np.uint16), src=np.ones(n, np.uint8))
    os.replace(tmp, os.path.join(OUT, name + '.npz'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max_pos', type=int, default=0); ap.add_argument('--keep', type=float, default=0.25)
    ap.add_argument('--procs', type=int, default=2); ap.add_argument('--shard', type=int, default=500000)
    ap.add_argument('--skip_lines', type=int, default=-1); ap.add_argument('--stm_relative', action='store_true', help='(db cp is WHITE-relative, verified vs Stockfish; default converts)')
    ap.add_argument('--test_lines', type=int, default=0, help='debug: just parse N lines and report stats')
    a = ap.parse_args()
    skip = a.skip_lines
    if skip < 0:
        skip = json.load(open(PROG))['lines'] if os.path.exists(PROG) else 0
    cmd = 'zstd -dc %s 2>/dev/null | tail -n +%d' % (SRC, skip + 1)
    p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, text=True, bufsize=1 << 20)
    pool = mp.Pool(a.procs)
    CH = 5000; sizes = []; lines_done = skip; total = 0; buf = []; idx = 0; t0 = time.time()
    def chunks():
        c = []
        for ln in p.stdout:
            if ln.endswith('\n'):          # ignore a truncated final line of a partial download
                c.append(ln)
            if len(c) >= CH:
                sizes.append(len(c)); yield c; c = []
        if c:
            sizes.append(len(c)); yield c
    for k, rows in enumerate(pool.imap(_work, ((c, not a.stm_relative, a.keep, k) for k, c in enumerate(chunks())))):
        lines_done += sizes.pop(0); buf += rows; total += len(rows)
        if a.test_lines:
            if lines_done - skip >= a.test_lines: break
            continue
        if len(buf) >= a.shard:
            flush(buf, idx); idx += 1; buf = []
            json.dump({'lines': lines_done}, open(PROG, 'w'))   # (lines of the last full chunk; buffered rows flushed)
            print('[lichess] lines=%d positions=%d (%.0f pos/s)' % (lines_done, total, total / (time.time() - t0)), flush=True)
        if a.max_pos and total >= a.max_pos: break
    if buf and not a.test_lines:
        flush(buf, idx); json.dump({'lines': lines_done}, open(PROG, 'w'))
    p.kill(); pool.terminate()
    print('done lines', lines_done, 'positions', total, 'rate %.0f pos/s' % (total / (time.time() - t0)))
    if a.test_lines:
        return buf


if __name__ == '__main__':
    r = main()
    if r:
        import pickle; pickle.dump(r, open('/private/tmp/claude-501/s/722545885832/scratchpad/lt.pkl', 'wb'))
