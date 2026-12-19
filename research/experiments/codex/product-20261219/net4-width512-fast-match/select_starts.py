import hashlib, io, json, random, re, zipfile, subprocess
from pathlib import Path
import chess, chess.engine, chess.pgn
root = Path(__file__).resolve().parent
src = root.parent/'net4-quiet-time'
sf = root.parent/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
data = src/'input.zip'
assert sha(data)=='b45f7e7937a2137e11bb88d875c6ccfc013838e23312e2eefa72d557892d6346'
assert sha(sf)=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
games = zipfile.ZipFile(data).read('twic1600.pgn').decode('latin-1').split('[Event ')[1:]
key = lambda fen: tuple(fen.split()[:4])
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from collections import Counter
prior=json.loads((root.parent/'net4-scale812-match/opening-audit.json').read_bytes())
blind=json.loads((root.parent/'net4-state-blind/starts.json').read_bytes())
sample=json.loads((root.parent/'net4-width512/Stage1/sample.json').read_bytes())['cases']
seen={key(f) for f in prior['excluded']}
seen.update(key(x['fen']) for x in prior['audit']+blind)
skip={x['game'] for x in sample+blind}
for x in sample:
    seen.update(key(p['fen']) for p in x['picks'])
    b=chess.Board()
    for m in x['history'][:16]: b.push_uci(m)
    seen.add(key(b.fen()))
excluded=sorted(' '.join(k) for k in seen)
order=list(range(len(games)))
random.Random(16122603).shuffle(order)
def candidates():
    for i in order:
        if i+1 in skip: continue
        stream=io.StringIO('[Event '+games[i])
        h=chess.pgn.read_headers(stream)
        code=h.get('ECO','')
        if not re.fullmatch('[A-E][0-9]{2}',code) or 'FEN' in h: continue
        stream.seek(0)
        g=chess.pgn.read_game(stream)
        moves=list(g.mainline_moves())[:16]
        if len(moves)!=16 or g.errors: continue
        b=chess.Board()
        san=[]
        for m in moves:
            san.append(b.san(m))
            b.push(m)
        if key(b.fen()) in seen or b.is_check() or b.is_game_over() or b.legal_moves.count()<2: continue
        seen.add(key(b.fen()))
        yield dict(game=i+1,code=code,fen=b.fen(),san=' '.join(san),selected=False)
def grade(engine,rows):
    for row in rows:
        def score(n):
            result=None
            with engine.analysis(chess.Board(row['fen']),chess.engine.Limit(nodes=n),game=object()) as analysis:
                for info in analysis:
                    if info.get('pv') and 'score' in info and not info.get('upperbound') and not info.get('lowerbound'):
                        result=info['score'].white().score(mate_score=30000)
            return result
        x=row['initial_cp']=score(30000)
        if x is not None and 40<=abs(x)<=170: row['cp']=score(100000)
from itertools import islice
codes,lines,audit=Counter(),[],[]
stream=candidates()
with ExitStack() as stack:
    engines=[stack.enter_context(chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW)) for _ in range(6)]
    for e in engines: e.configure({'Threads':1,'Hash':32})
    pool=stack.enter_context(ThreadPoolExecutor(6))
    while len(lines)<300:
        rows=list(islice(stream,240))
        if not rows: break
        jobs=[pool.submit(grade,e,rows[i::6]) for i,e in enumerate(engines)]
        for job in jobs: job.result()
        audit.extend(rows)
        for row in rows:
            code=row['code']
            cp=row.get('cp') or 0
            if len(lines)<300 and codes[code]<8 and 50<=abs(cp)<=135 and cp*row['initial_cp']>0:
                row['selected']=True
                lines.append((f"{code}-twic1600-{row['game']}",row['san']))
                codes[code]+=1
        print(len(audit),len(lines),len(codes),flush=True)
with (root/'opening-audit.json').open('x') as f:
    json.dump(dict(sf=sha(sf),twic=sha(data),seed=16122603,excluded_games=sorted(skip),excluded=excluded,audit=audit),f,indent=2)
assert len(lines)==300
with (root/'openings.py').open('x') as f:
    f.write("LINES = (\n"+''.join(f"    {x!r},\n" for x in lines)+")\n")
