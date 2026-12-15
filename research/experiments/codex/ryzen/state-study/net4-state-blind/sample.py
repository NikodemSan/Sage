import chess,chess.pgn,hashlib,json,zipfile,io,re,random
from pathlib import Path
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
src=Path('../net4-scale812-match')
ex=json.load(open(src/'opening-audit.json'))
key=lambda fen:' '.join(fen.split()[:4])
seen=set(ex['excluded'])|{key(x['fen']) for x in ex['audit']}
for f in (src/'evidence').glob('cpu*/match.jsonl'):
    seen.update(key(r['request']['fen']) for r in map(json.loads,f.open()) if r['event']=='move')
data=Path('../net4-quiet-time/input.zip')
assert sha(data)==ex['twic']
games=zipfile.ZipFile(data).read('twic1600.pgn').decode('latin-1').split('[Event ')[1:]
order=list(range(len(games)))
rng=random.Random(15122239)
rng.shuffle(order)
out=[];codes=set()
for i in order:
    stream=io.StringIO('[Event '+games[i])
    h=chess.pgn.read_headers(stream);code=h.get('ECO','')
    if not re.fullmatch('[A-E][0-9]{2}',code) or code in codes or 'FEN' in h:continue
    if any(not h.get(t,'').isdigit() or int(h[t])<2250 for t in ['WhiteElo','BlackElo']):continue
    stream.seek(0);game=chess.pgn.read_game(stream)
    moves=list(game.mainline_moves())[:16]
    if len(moves)!=16 or game.errors:continue
    b=chess.Board()
    for m in moves:b.push(m)
    if key(b.fen()) in seen or b.is_game_over() or b.legal_moves.count()<2: continue
    codes.add(code);seen.add(key(b.fen()))
    schedule={}
    flip=[0,1]*5;rng.shuffle(flip)
    for j in range(10):
        p=24+j*4+2*rng.randrange(2)
        for k in range(2):schedule[p+k]='FW' if k==flip[j] else 'WF'
    out.append(dict(id=len(out),eco=code,game=i+1,fen=b.fen(),moves=[m.uci() for m in moves],schedule=schedule))
    if len(out)==36:break
assert len(out)==36
old=json.load(open(src/'evidence/plan.json'))
print(old['files'].keys(),old['source'])
with open('starts.json','x') as f:json.dump(out,f,indent=1)
print(len(out),sha('starts.json'))
