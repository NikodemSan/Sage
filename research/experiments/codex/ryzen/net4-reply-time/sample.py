"""Freeze the independent paired root-decision test before either build sees TWIC."""
import chess,chess.pgn,io,zipfile,random,re,json,difflib,hashlib,subprocess,sys,urllib.request
from pathlib import Path
R=Path(__file__).resolve().parent
PREV=R.parent/'net4-quiet-budget'
PIN='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38'
NET='e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6'
URL='https://theweekinchess.com/zips/twic1600g.zip'
ZIP='b45f7e7937a2137e11bb88d875c6ccfc013838e23312e2eefa72d557892d6346'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def save(p,d):
    with p.open('x',encoding='utf8',newline='') as f:json.dump(d,f,indent=2,sort_keys=True);f.write('\n')
def canon(fen):return ' '.join(fen.split()[:4])
def extract():
    z=R.parent/'net4-quiet-time'/'input.zip'
    if not z.exists(): raise FileNotFoundError(z)
    assert sha(z)==ZIP
    games=zipfile.ZipFile(z).read('twic1600.pgn').decode('latin-1').split('[Event ')[1:]
    ignore=set(); sources={}
    for d in ('net4-occupancy-v9-120p05','net4-pawn-key-v9-120p05','net4-occupancy-vs-pin-120p05'):
        root=R.parent/d/'evidence'; summary=root/'SUMMARY.json'
        sources[d]=sha(summary)
        for lane in load(summary)['lanes']:
            path=root/('cpu'+str(lane['cpu']))/'match.jsonl'
            assert sha(path)==lane['hashes']['match.jsonl']
            for record in map(json.loads,path.open(encoding='utf8')):
                if record['event']=='move':ignore.add(canon(record['request']['fen']))
    for f in ['fixed-cases.json','timed-cases.json']:
        ignore.update(canon(v['fen']) for v in load(R.parent/'net4-incremental-pawn-key'/f))
    prior=load(R.parent/'net4-quiet-time'/'timed-cases.json')
    assert len(prior)==144
    sources['old_twic']=sha(R.parent/'net4-quiet-time'/'timed-cases.json')
    omit={v['game'] for v in prior}
    for v in prior:ignore.update(canon(f) for f in v['prefix'][12:]+[v['fen']])
    seed=random.Random(160014)
    slots=[(turn,side) for turn in (16,20,24,28,32,36) for side in (0,1) for _ in range(12)]
    seed.shuffle(slots)
    order=list(range(len(games)));seed.shuffle(order)
    used=set();starts=set();cases=[]
    for i in order:
        if i+1 in omit:continue
        stream=io.StringIO('[Event '+games[i]);h=chess.pgn.read_headers(stream)
        code=h.get('ECO','')
        if not re.fullmatch('[A-E][0-9]{2}',code) or code in used or 'FEN' in h:continue
        if any(not h.get(tag,'').isdigit() or int(h[tag])<2250 for tag in ['BlackElo','WhiteElo']):continue
        stream.seek(0);g=chess.pgn.read_game(stream)
        if g.errors:continue
        turn,side=slots[len(cases)]
        stop=2*(turn-1)+side
        moves=list(g.mainline_moves())[:stop]
        if len(moves)!=stop:continue
        b=g.board();prefix=[]
        for m in moves:
            prefix.append(b.fen());b.push(m)
        if b.is_game_over() or b.legal_moves.count()<2 or len(b.piece_map())<10:continue
        if any(canon(f) in ignore for f in prefix[12:]+[b.fen()]) or canon(prefix[16]) in starts:continue
        ignore.update(canon(f) for f in prefix[12:]+[b.fen()])
        used.add(code);starts.add(canon(prefix[16]))
        cases.append(dict(game=i+1,eco=code,opening=h.get('Opening',''),fen=b.fen(),prefix=prefix,moves=[m.uci() for m in moves]))
        if len(cases)==len(slots):break
    print('cases',len(cases),'excluded positions',len(ignore))
    assert len(cases)==144 and len({canon(c['fen']) for c in cases})==144
    save(R/'timed-cases.json',cases)
    save(R/'inputs.json',dict(source=URL,zip_sha=ZIP,archives=sources,seed=160014))
if __name__=='__main__':extract()
