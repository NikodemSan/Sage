"""Isolated tablebase repro on the two complete sets of recorded games."""
import chess
import chess.syzygy
import gzip
import json
import random
import statistics
import time
from difflib import unified_diff
from build import HERE, ROOT, replace

def source():
    old = (ROOT/'agent.py').read_text(encoding='utf8')
    helper = (HERE/'queen_rook.py').read_text(encoding='utf8').rstrip()
    new = replace(old,'def tb_root_move(board):', helper+'\n\n\ndef tb_root_move(board):')
    anchor = '        for m in board.legal_moves:'
    new = replace(new,anchor,'''        fast = queen_rook_move(board)
        if fast is not None:
            return fast
''' + '\n' + anchor)
    (HERE/'tablebase.patch').write_text(''.join(unified_diff(old.splitlines(True),new.splitlines(True),
                                                             'a/agent.py','b/agent.py')),newline='\n')
    return old, new

def load(s, tb):
    start = s.index('def queen_rook_move(' if 'def queen_rook_move(' in s else 'def tb_root_move(')
    section = s[start:s.index('\nprint(',start)]
    env = dict(chess=chess, TB=tb, TB_MAX_PIECES=4)
    exec(compile(section,'agent.py','exec'),env)
    return env['tb_root_move']


def positions():
    for folder in ('screen','confirm'):
        for path in sorted((HERE/folder).glob('b*.json.gz')):
            for row in json.loads(gzip.decompress(path.read_bytes())):
                for game in row['games']:
                    b = chess.Board(row['fen'])
                    for i, (m,us,cp,d,n,fb) in enumerate(game['log']):
                        if (chess.popcount(b.occupied)==4 and b.queens & b.occupied_co[b.turn]
                                and b.rooks & b.occupied_co[not b.turn] and not fb and cp is None):
                            yield dict(folder=folder,i=row['i'],white=game['white'],ply=i,
                                       fen=b.fen(),observed_us=us,move=m,
                                       flag=game['reason']=='time' and i+1==len(game['log']))
                        b.push_uci(m)


def main():
    with chess.syzygy.open_tablebase(str(ROOT/'syzygy')) as tb:
        funcs = [load(s,tb) for s in source()]
        rng = random.Random(933)
        rows = []
        for r in positions():
            b = chess.Board(r['fen'])
            r['dtz'] = tb.probe_dtz(b)
            r['wdl'] = tb.probe_wdl(b)
            for k in rng.sample([0,1],2):
                start = time.perf_counter_ns()
                move = funcs[k](b)
                us = (time.perf_counter_ns()-start)/1000
                assert b.fen()==r['fen'] and not b.move_stack
                assert move == r['move'], (k,move,r)
                r['fast_us' if k else 'stock_us'] = us
            rows.append(r)
        assert sum(r['flag'] for r in rows)==3
        for k in ['stock_us','fast_us']:
            vals = [r[k] for r in rows]
            print(k,len(vals),statistics.median(vals),max(vals),sum(vals))
        print([r for r in rows if r['flag']])
        (HERE/'tablebase.json').write_text(json.dumps(rows,indent=2)+'\n',newline='\n')

if __name__=='__main__':
    main()
