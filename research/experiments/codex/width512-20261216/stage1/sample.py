"""Freeze game histories independently of engine moves, evaluation and outcome."""
from pathlib import Path
import hashlib, io, itertools, json, random, re, zipfile
import chess.pgn

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parents[1]
SEED = 16122601
def read(p): return json.loads(p.read_bytes())
def key(fen): return " ".join(fen.split()[:4])

def select():
    rng = random.Random(SEED)
    match = BASE / 'net4-scale812-match'
    blind = BASE / 'net4-state-blind'
    audit = read(match/'opening-audit.json')
    exclude = set(audit['excluded']) | {key(x['fen']) for x in audit['audit']}
    exclude.update(key(r['fen']) for r in read(ROOT.parent/'test.json'))
    exclude.update(key(r['fen']) for r in read(blind/'scored.json'))
    exclude.update(key(r['fen']) for r in read(blind/'starts.json'))
    for f in (match/'evidence').glob('cpu*/match.jsonl'):
        exclude.update(key(r['request']['fen']) for r in map(json.loads,f.open()) if r['event']=='move')
    data = BASE/'net4-quiet-time/input.zip'
    sha = hashlib.sha256(data.read_bytes()).hexdigest()
    assert sha == audit['twic'] == 'b45f7e7937a2137e11bb88d875c6ccfc013838e23312e2eefa72d557892d6346'
    games = zipfile.ZipFile(data).read('twic1600.pgn').decode('latin-1').split('[Event ')[1:]
    ids = list(range(len(games)))
    rng.shuffle(ids)
    used = set()
    cases = []
    orders = [''.join(p) for p in itertools.permutations('ABC')]
    n_excluded = len(exclude)
    for gid in ids:
        buf = io.StringIO('[Event '+games[gid])
        tags = chess.pgn.read_headers(buf)
        eco = tags.get('ECO','')
        if 'FEN' in tags or not re.fullmatch('[A-E][0-9]{2}',eco) or eco in used: continue
        if any(not tags.get(t,'').isdigit() or int(tags[t])<2250 for t in ('WhiteElo','BlackElo')): continue
        buf.seek(0)
        game = chess.pgn.read_game(buf)
        moves = list(game.mainline_moves())[:72]
        if game.errors or len(moves)<65: continue
        b = chess.Board()
        windows = [[] for _ in range(6)]
        parity = rng.randrange(2)
        for ply,move in enumerate(moves,1):
            b.push(move)
            if ply<16: continue
            j = (ply-16)//9
            if j>5: break
            if ply==16 and key(b.fen()) in exclude: break
            if ply%2 != (j+parity)%2 or key(b.fen()) in exclude: continue
            if b.is_game_over() or b.is_repetition(3) or b.is_fifty_moves() or b.legal_moves.count()<2: continue
            if len(b.piece_map())<9: continue
            windows[j].append((ply,b.fen()))
        if not all(windows): continue
        selected = [rng.choice(bucket) for bucket in windows]
        if len({key(f) for _,f in selected})!=6: continue
        index = len(cases)
        used.add(eco)
        exclude.update(key(f) for _,f in selected)
        # Each game sees all six orders. Rotate by block to balance order within each lane and phase.
        picks = [dict(ply=p,fen=f,order=orders[(j+index//6+index%6)%6]) for j,(p,f) in enumerate(selected)]
        cases.append(dict(id=index,game=gid+1,eco=eco,history=[m.uci() for m in moves[:selected[-1][0]]],picks=picks))
        if len(cases)==120: break
    assert len(cases)==120, len(cases)
    return dict(seed=SEED,twic=sha,excluded=n_excluded,cases=cases)

if __name__=='__main__':
    data=select()
    with (ROOT/'sample.json').open('x') as f: json.dump(data,f,indent=1)
    print(len(data['cases']),'games',data['excluded'],'prior keys excluded')
