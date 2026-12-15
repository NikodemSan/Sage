"""Choose the first 48 qualifying ECO codes, without consulting either player."""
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
seen = set()
for name in ['net4-mirror','net4-occupancy-v9-120p05','net4-pawn-key-v9-120p05','net4-occupancy-vs-pin-120p05','net4-frontload-120p05','net4-epoch4-v9-120p05','net4-data-rebuild/thinkpad-v9']:
    p = json.loads((root.parent/name/'evidence/plan.json').read_bytes())
    seen.update(key(x['fen']) for s in p['schedule'].values() for x in s)
for name in ['quiet','reply']:
    p = root.parent/f'net4-{name}-time/timed-cases.json'
    if p.exists():
        for x in json.loads(p.read_bytes()):
            if 'prefix' in x and len(x['prefix'])>16:
                seen.add(key(x['prefix'][16]))
previous = json.loads((root.parent/'net4-frontload-120p05/screen.json').read_bytes())
seen.update(key(row['fen']) for row in previous['audit'])
import ast
old=root.parent/'net4-data-rebuild/two-pc/thinkpad-app/openings.py'
prev=ast.literal_eval(next(s.value for s in ast.parse(old.read_text()).body if isinstance(s,ast.Assign) and s.targets[0].id=='LINES'))
assert len(prev)==36
for _,line in prev:
    b=chess.Board()
    for move in line.split(): b.push_san(move)
    seen.add(key(b.fen()))
for file in [root.parent/'net4-data-rebuild/epoch4-match/desktop/plan.json']:
    p=json.loads(file.read_bytes())
    seen.update(key(x['fen']) for s in p['schedule'].values() for x in s)
seen.update(key(x['fen']) for x in json.loads((root.parent/'net4-scale812/test.json').read_bytes()))
excluded=sorted(' '.join(row) for row in seen)
order = list(range(len(games)))
random.Random(151230).shuffle(order)
codes, lines, audit = set(), [], []
with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as engine:
    engine.configure({'Threads':1,'Hash':32})
    for i in order:
        stream = io.StringIO('[Event '+games[i])
        h = chess.pgn.read_headers(stream)
        code = h.get('ECO','')
        if not re.fullmatch('[A-E][0-9]{2}',code) or code in codes or 'FEN' in h: continue
        if any(not h.get(t,'').isdigit() or int(h[t])<2250 for t in ['WhiteElo','BlackElo']): continue
        stream.seek(0)
        game = chess.pgn.read_game(stream)
        moves = list(game.mainline_moves())[:16]
        if len(moves)!=16 or game.errors: continue
        b = chess.Board()
        san = []
        for m in moves:
            san.append(b.san(m))
            b.push(m)
        if key(b.fen()) in seen or b.is_game_over() or b.legal_moves.count()<2: continue
        info = engine.analyse(chess.Board(b.fen()),chess.engine.Limit(depth=16),game=i)
        score = info['score'].white().score(mate_score=30000)
        assert info['depth']==16 and not info.get('upperbound') and not info.get('lowerbound')
        audit.append(dict(game=i+1,code=code,fen=b.fen(),cp=score,selected=abs(score)<=35))
        if abs(score)>35: continue
        lines.append((f'{code}-twic1600-{i+1}',' '.join(san)))
        seen.add(key(b.fen()))
        codes.add(code)
        if len(lines)==48: break
assert len(lines)==48
with (root/'opening-audit.json').open('x') as f:
    json.dump(dict(sf=sha(sf),twic=sha(data),seed=151230,prior_positions_excluded=len(excluded),excluded=excluded,audit=audit),f,indent=2)
with (root/'openings.py').open('x') as f:
    f.write("LINES = (\n"+''.join(f"    {x!r},\n" for x in lines)+")\n")
print('selected',len(lines),'from',len(audit))
