"""Independent TWIC games with separate coverage of the switch and sparse endings."""
from pathlib import Path
import hashlib,json,random,io,re,zipfile
import chess.pgn
R=Path(__file__).resolve().parent
D=R.parents[1]
def read(p):return json.loads(p.read_bytes())
def key(fen):return ' '.join(fen.split()[:4])
def select():
    seed=17122613
    rng=random.Random(seed)
    archive=D/'net4-quiet-time/input.zip'
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    assert digest=='b45f7e7937a2137e11bb88d875c6ccfc013838e23312e2eefa72d557892d6346'
    games=zipfile.ZipFile(archive).read('twic1600.pgn').decode('latin-1').split('[Event ')[1:]
    prior=read(D/'net4-width512-regions11/sample.json')['cases']
    avoid={c['game'] for c in prior}
    blocked={key(p['fen']) for c in prior for p in c['picks']}
    blocked.update(key(r['fen']) for r in read(R.parent/'test.json'))
    for name in ('scored','starts'):
        blocked.update(key(r['fen']) for r in read(D/f'net4-state-blind/{name}.json'))
    start=len(blocked)
    ids=list(range(1,len(games)+1))
    rng.shuffle(ids)
    groups=[(7,11,120),(12,15,120),(16,21,180),(22,32,300)]
    chosen=[[] for _ in groups]
    for gid in ids:
        if gid in avoid:continue
        buf=io.StringIO('[Event '+games[gid-1])
        header=chess.pgn.read_headers(buf)
        eco=header.get('ECO','')
        if 'FEN' in header or not re.fullmatch('[A-E][0-9]{2}',eco):continue
        if any(not header.get(t,'').isdigit() or int(header[t])<2250 for t in ('WhiteElo','BlackElo')):continue
        buf.seek(0)
        game=chess.pgn.read_game(buf)
        if game.errors:continue
        moves=list(game.mainline_moves())
        b=chess.Board()
        slots=[[] for _ in groups]
        for j,m in enumerate(moves,1):
            b.push(m)
            if j<16 or j>=len(moves):continue
            n=chess.popcount(b.occupied)
            for k,(lo,hi,limit) in enumerate(groups):
                if len(chosen[k])>=limit or not lo<=n<=hi:continue
                if j%2!=len(chosen[k])%2:continue
                if b.legal_moves.count()<2 or b.is_game_over() or b.is_repetition(3) or b.is_fifty_moves():continue
                fen=b.fen()
                if key(fen) not in blocked:slots[k].append((j,fen))
        for k,seq in enumerate(slots):
            if not seq:continue
            j,fen=rng.choice(seq)
            blocked.add(key(fen))
            chosen[k].append(dict(game=gid,eco=eco,history=[m.uci() for m in moves[:j]],picks=[dict(ply=j,fen=fen)]))
            break
        if sum(map(len,chosen))==720:break
    assert list(map(len,chosen))==[120,120,180,300],list(map(len,chosen))
    lanes=[[] for _ in range(6)]
    for collection in chosen:
        for parity in [0,1]:
            part=collection[parity::2]
            rng.shuffle(part)
            for j,c in enumerate(part):
                lane=j%6
                c['picks'][0]['order']=('BC','CB')[(j//6+parity+lane)%2]
                lanes[lane].append(c)
    for lane in lanes:rng.shuffle(lane)
    cases=[c for block in zip(*lanes,strict=True) for c in block]
    for j,c in enumerate(cases):c['id']=j
    assert len(set(c['game'] for c in cases))==720
    assert not avoid.intersection(c['game'] for c in cases)
    return dict(seed=seed,twic=digest,groups=groups,excluded=start,cases=cases)
if __name__=='__main__':
    data=select()
    with (R/'sample.json').open('x') as f:json.dump(data,f,indent=1)
    print('Frozen',len(data['cases']),hashlib.sha256((R/'sample.json').read_bytes()).hexdigest())

