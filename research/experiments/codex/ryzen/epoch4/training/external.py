"""Freeze an independent Sage-game evaluation set. No model used for selection."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from calibrate import sf,digest
import random,subprocess,hashlib,json,chess,chess.engine,ctypes
R=Path(__file__).resolve().parent
seed=151226
def sample():
    pool=[]
    seen=set()
    logs={}
    rng=random.Random(seed)
    for name in ('net4-occupancy-v9-120p05','net4-pawn-key-v9-120p05','net4-frontload-120p05'):
        root=R.parent/name/'evidence'
        summary=json.loads((root/'SUMMARY.json').read_bytes())
        for lane in summary['lanes']:
            f=root/f"cpu{lane['cpu']}/match.jsonl"
            raw=f.read_bytes()
            h=hashlib.sha256(raw).hexdigest()
            assert lane['hashes'][f.name]==h
            logs[name+'/'+f.parent.name]=h
            game=[]
            for r in map(json.loads,raw.splitlines()):
                if r['event']=='game':
                    rng.shuffle(game)
                    pool.extend(game[:18])
                    game=[]
                if r['event']!='move' or r['engine']!='pin':continue
                b=chess.Board(r['request']['fen'])
                key=(b.board_fen(),b.turn)
                if key in seen or b.is_check() or b.halfmove_clock>=80 or len(b.piece_map())<=6 or b.legal_moves.count()<2:continue
                seen.add(key)
                game.append(dict(fen=b.fen(),source=name,game=r['pair'],cpu=lane['cpu']))
    return pool,logs
def analyze(work):
    cpu,rows=work
    results=[]
    with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as e:
        e.configure({'Threads':1,'Hash':32})
        for j,r in enumerate(rows):
            b=chess.Board(r['fen'])
            info=e.analyse(b,chess.engine.Limit(nodes=30000),game=j)
            m=info['pv'][0]
            cp=info['score'].relative.score()
            accepted=cp is not None and abs(cp)<=1000 and not b.is_capture(m) and not m.promotion and not info.get('upperbound') and not info.get('lowerbound')
            results.append(dict(**r,cp=cp,move=m.uci(),nodes=info['nodes'],depth=info['depth'],quiet=bool(accepted)))
    return results
if __name__=='__main__':
    pool,logs=sample()
    with ThreadPoolExecutor(4) as executor:
        rows=sum(executor.map(analyze,[(i,pool[i::4]) for i in range(4)]),[])
    assert len(pool)==len(rows)
    Path('external.json').write_text(json.dumps(dict(logs=logs,seed=seed,teacher=digest,positions=rows),indent=1))
    print(len(rows),sum(x['quiet'] for x in rows))
