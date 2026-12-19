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
prior=json.loads((root.parent/'net4-width512-120p05/opening-audit.json').read_bytes())
blind=json.loads((root.parent/'net4-state-blind/starts.json').read_bytes())
sample=json.loads((root.parent/'net4-width512/Stage1/sample.json').read_bytes())['cases']
seen={key(f) for f in prior['excluded']}
seen.update(key(x['fen']) for x in prior['audit']+blind)
skip={x['game'] for x in sample+blind+prior['audit']}
skip.update(prior['excluded_games'])
for folder in ['net4-epoch4-v9-120p05','net4-mirror','net4-scale812-match','net4-width512-match']:
    extra=json.loads((root.parent/folder/'opening-audit.json').read_bytes())
    seen.update(key(x['fen']) for x in extra['audit'])
    skip.update(x['game'] for x in extra['audit'])
for x in sample:
    seen.update(key(p['fen']) for p in x['picks'])
    b=chess.Board()
    for m in x['history'][:16]: b.push_uci(m)
    seen.add(key(b.fen()))
excluded=sorted(' '.join(k) for k in seen)
order=list(range(len(games)))
random.Random(16122605).shuffle(order)
def candidates():
    for i in order:
        if i+1 in skip: continue
        stream=io.StringIO('[Event '+games[i])
        h=chess.pgn.read_headers(stream)
        code=h.get('ECO','')
        if not re.fullmatch('[A-E][0-9]{2}',code) or 'FEN' in h: continue
        if any(not h.get(t,'').isdigit() or int(h[t])<2250 for t in ['WhiteElo','BlackElo']): continue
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
from itertools import islice
pool=list(islice(candidates(),576))
assert len({r['code'] for r in pool})>=100
print(len(pool),'candidates',len({r['code'] for r in pool}),'ECO codes')
with (root/'pool.json').open('x') as f:
    json.dump(dict(sf=sha(sf),twic=sha(data),seed=16122605,excluded_games=sorted(skip),excluded=excluded,candidates=pool),f,indent=2)
