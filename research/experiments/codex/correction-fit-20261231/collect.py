"""Observe the unmodified stock policy, then re-search sampled boards with clean state."""
import gzip, json, os, random, re, time
from multiprocessing import get_context
from concurrent.futures import ProcessPoolExecutor
import build
from build import HERE, ROOT, CORES, replace
GAMES = ROOT/'research/experiments/claude/sage6-20261231/games'
COLUMNS = 'raw corrected depth pawn us them reply four opp_pawn opp_us opp_them minor major kings heavy last threats both'.split()
# Shadow tables use separate slots in corrnp. No new history ever affects the sampler.
SHADOW = """
@fixed((int32[::1], int64, int64, int64, int64))
def group_index(st, side, pkey, p1, group):
    bb = st.view(np.uint64)
    if group == 3:
        return piece_key(st, 2)
    if group == 4:
        h = (bb[TYPE + WR] * MIX[0]) ^ (bb[TYPE + WQ] * MIX[1]) ^ (bb[TYPE + WK] * MIX[2])
        h ^= ((bb[TYPE + WR] | bb[TYPE + WQ]) & bb[COLOUR]) * MIX[3]
    elif group == 5:
        h = np.uint64(pkey) * MIX[1] ^ (bb[TYPE + WK] * MIX[2])
    elif group == 6:
        h = np.uint64(pkey) * MIX[0] ^ (bb[TYPE + WR] * MIX[1]) ^ (bb[TYPE + WQ] * MIX[2])
    elif group == 7:
        return max(0, p1)
    elif group == 8:
        h = (np.uint64(threat_map(st, side)) & bb[COLOUR + side]) * MIX[3]
    else:
        h = np.uint64(piece_key(st, 0)) * MIX[2] ^ np.uint64(piece_key(st, 1)) * MIX[3]
    return np.int64((h ^ (h >> np.uint64(32))) >> np.uint64(50))

"""
SAMPLE = """
        take = state['take']
        if (take[0] >= 0 and take[0] < 96 and ply >= 2 and depth >= 1
            and abs(raw) < 600 and (sinfo[SI_NODES] & 127) == 1):
            t = take[0]
            take[0] += 1
            for j in range(120): state['board'][t,j] = bd[j]
            for j in range(26): state['position'][t,j] = st[j]
            x = state['samples'][t]
            x[0] = raw
            x[1] = static_eval
            x[2] = depth
            x[3] = corr[side,pkey & 16383]
            x[4] = corrnp[side,side,piece_key(st,side)]
            x[5] = corrnp[side^1,side,piece_key(st,side^1)]
            p1 = ss[row-1,SS_PT]
            p2 = ss[row-2,SS_PT]
            p4 = ss[row-4,SS_PT] if ply >= 4 else -1
            x[6] = corrcont[p2,p1] if min(p2,p1)>=0 else 0
            x[7] = corrcont[p4,p1] if min(p4,p1)>=0 else 0
            x[8] = corr[side^1,pkey & 16383]
            x[9] = corrnp[side,side^1,piece_key(st,side)]
            x[10] = corrnp[side^1,side^1,piece_key(st,side^1)]
            for j in range(3,10):
                x[8+j] = corrnp[j,side,group_index(st,side,pkey,p1,j)]
"""
def generate():
    assert build.sha(ROOT/'weights.npz') == build.NET
    s = (ROOT/'zsearch.py').read_text('utf8')
    anchor = '@fixed(\n    (\n        int32[:, ::1],\n        int16[:, :, ::1],\n        int16[:, ::1],'
    code = s[s.index('if THREATHIST:'+chr(10)+'    from zeval'):s.index('@njit(cache=False, inline='+chr(34)+'always'+chr(34)+')'+chr(10)+'def hist_row')]
    s = replace(s,code,'')
    s = replace(s,anchor,code+SHADOW+anchor)
    anchor = '    a = abs(b)\n    i = pkey'
    s = replace(s,anchor,'''    a = abs(b)
    for group in range(3,10):
        j = group_index(st,side,pkey,p1,group)
        corrnp[group,side,j] += b - np.int64(corrnp[group,side,j]) * a // CORR_LIM
    i = pkey''')
    s = replace(s,'("corrnp", np.int16, (3, 2, CORR_SIZE)),','''("corrnp", np.int16, (10, 2, CORR_SIZE)),
        ("take", np.int64, (1,)),
        ("samples", np.int32, (96,18)),
        ("board", np.int8, (96,120)),
        ("position", np.int32, (96,26)),''')
    s = replace(s,'        ss[row, SS_EVAL] = static_eval','        ss[row, SS_EVAL] = static_eval'+SAMPLE)
    build.save(s)

def init(cores):
    global student, teacher, zb, np
    core = cores.get()
    build.activate(core)
    import numpy as np, zboard as zb, zengine, agent
    if core == CORES[0]:
        build.verify(agent)
    student, teacher = agent.ENGINE, zengine.Engine(str(agent.PATH))
    teacher._storage['take'][0] = -1

def to_fen(bd, st):
    ranks = [''.join('.PNBRQKpnbrqk'[p] for p in bd[j:j+8]) for j in range(91,20,-10)]
    board = re.sub(r'[.]+',lambda m:str(len(m[0])),'/'.join(ranks))
    rights = ''.join(v for i,v in enumerate('KQkq') if st[2] & (1<<i)) or '-'
    ep = '-' if not st[1] else 'abcdefgh'[st[1]%10-1]+str(st[1]//10-1)
    return f"{board} {'wb'[st[0]]} {rights} {ep} {st[3]} 1"

def visit(job):
    idx, fen = job
    e = student
    e.new_game()
    e.sinfo[:] = 0
    data = e._storage
    data['take'][0] = 0
    e.search(fen,1000000,1000000,max_depth=16,allow_rescue=False)
    rows = []
    t = teacher
    seen = set()
    for i in range(data['take'][0]):
        pos = to_fen(data['board'][i], data['position'][i])
        if pos in seen:
            continue
        seen.add(pos)
        t.new_game()
        t.sinfo[:] = 0
        _, val, depth = t.search(pos,1000000,1000000,max_depth=8,allow_rescue=False)
        if depth != 8 or abs(val)>=2000:
            continue
        quiet = int(not (t.last_move & (zb.F_CAPTURE | zb.M_PROMO)))
        rows.append([idx,pos,*data['samples'][i].tolist(),int(val),quiet])
    return rows

def positions():
    import chess.pgn, io
    found = {}
    for path in sorted(GAMES.glob('level-120*.pgn.gz')):
        with gzip.open(path,'rt') as f:
            while (g:=chess.pgn.read_game(f)) is not None:
                b = g.board()
                key = b.fen()
                if key in found:
                    continue
                moves = list(g.mainline_moves())
                for m in moves[:min(len(moves)//2,(len(found)%6)*8)]:
                    b.push(m)
                if not b.is_game_over():
                    found[key] = b.fen()
    items=list(found.values())
    random.Random(6501).shuffle(items)
    return items[:336]

if __name__ == '__main__':
    generate()
    start=time.monotonic()
    ctx=get_context('spawn')
    cores=ctx.Queue()
    for c in CORES: cores.put(c)
    jobs=list(enumerate(positions()))
    print('openings',len(jobs),flush=True)
    total=0
    with ProcessPoolExecutor(len(CORES),initializer=init,initargs=(cores,)) as pool:
        with gzip.open(HERE/'samples.tmp','wt') as f:
            for n,rows in enumerate(pool.map(visit,jobs)):
                for row in rows:
                    f.write(json.dumps(row,separators=(',',':'))+'\n')
                total+=len(rows)
                if n%48==0: print(n,total,round(time.monotonic()-start),flush=True)
    (HERE/'samples.tmp').replace(HERE/'samples.jsonl.gz')
    print('done',len(jobs),total,round(time.monotonic()-start),flush=True)
