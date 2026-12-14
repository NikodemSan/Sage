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
    z=R/'input.zip'
    if not z.exists():
        with urllib.request.urlopen(urllib.request.Request(URL,headers={'User-Agent':'Sage chess research/1.0','Accept':'application/zip,*/*'}),timeout=30) as resp:z.open('xb').write(resp.read())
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
    seed=random.Random(160013)
    slots=[(turn,side) for turn in (16,20,24,28,32,36) for side in (0,1) for _ in range(12)]
    seed.shuffle(slots)
    order=list(range(len(games)));seed.shuffle(order)
    used=set();starts=set();cases=[]
    for i in order:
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
        used.add(code);starts.add(canon(prefix[16]))
        cases.append(dict(game=i+1,eco=code,opening=h.get('Opening',''),fen=b.fen(),prefix=prefix,moves=[m.uci() for m in moves]))
        if len(cases)==len(slots):break
    print('cases',len(cases),'excluded positions',len(ignore))
    assert len(cases)==144 and len({canon(c['fen']) for c in cases})==144
    save(R/'timed-cases.json',cases)
    checks=load(PREV/'verified.json')['additional'];tasks=load(PREV/'plan.json')['tasks']
    keys=sorted({q['key'] for arr in checks.values() for q in arr if q['playable']})
    extra=load(PREV/'cohort.json')['cases']
    keys+=[extra[j]['key'] for j in [0,3,5]]
    assert len(set(keys))==12
    fixed=[]
    for k in keys:
        t=tasks[k];b=chess.Board(t['start']);prefix=[]
        for u in t['prefix']:prefix.append(b.fen());b.push_uci(u)
        assert b.fen()==t['fen']
        fixed.append(dict(fen=b.fen(),prefix=prefix,key=k))
    save(R/'fixed-cases.json',fixed)
    return sources
def prep():
    src=subprocess.check_output(['git','-C',str(R.parent.parent/'Sage'),'archive','--format=zip',PIN+':sage_epyc'])
    builds={}
    for arm in ('pin','candidate'):
        root=R/'engines'/arm
        root.mkdir(parents=True)
        zipfile.ZipFile(io.BytesIO(src)).extractall(root)
        z=root/'zsearch.py'
        assert sha(root/'weights.npz')==NET
        if arm=='candidate':
            orig=z.read_text(encoding='utf8')
            ending='\r\n' if b'\r\n' in z.read_bytes() else '\n'
            text=orig
            for a,b in (('    lmp_limit = (LMP_BASE','    quiet_legal = 0\n    lmp_limit = (LMP_BASE'),
                        ('depth <= 8 and legal >= lmp_limit','depth <= 8 and quiet_legal >= lmp_limit'),
                        ('        legal += 1\n        sc[i] = SC_TRIED','        legal += 1\n        if is_quiet:\n            quiet_legal += 1\n        sc[i] = SC_TRIED')):
                assert text.count(a)==1
                text=text.replace(a,b)
            z.write_bytes(text.replace('\n',ending).encode())
            (R/'candidate.patch').write_bytes(''.join(difflib.unified_diff(orig.splitlines(True),text.splitlines(True),'a/zsearch.py','b/zsearch.py')).encode())
        builds[arm]={p.name:sha(p) for p in root.iterdir() if p.suffix in ('.py','.npz')}
    assert [k for k in builds['pin'] if builds['pin'][k]!=builds['candidate'][k]]==['zsearch.py']
    builds['trace']=load(PREV/'build.json')['sources']['pin']
    return builds
if __name__=='__main__':
    sources=extract();builds=prep()
    save(R/'plan.json',dict(source=PIN,net=NET,engines=builds,source_url=URL,input_hash=ZIP,archives=sources,
        scripts={n:sha(R/n) for n in ['prepare.py','bench.py','grade.py','candidate.patch']},
        timed_cases_sha256=sha(R/'timed-cases.json'),fixed_cases_sha256=sha(R/'fixed-cases.json'),
        grade_engine='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911',
        cpus=[0,2,4,6,8,10],hard_ms=1500,soft_ms=15000,depths=[20,22],threads=1,hash_mib=64,
        design='12 prior regression decisions at D14 for identical clean versus traced work. Then 144 fresh games, one per ECO. Sample by game headers, ply and overlap only. Reconstruct all history and search the last three same-side turns at D8. Six lanes. ABBA on even and BAAB on odd lanes. Reverse case order in second half. No early stopping or timing retries.',
        decision='Compare forced Stockfish grades at D20/D22 on every disagreement plus unrestricted reference. Primary outcome is mean signed 40cp gain/loss at BOTH depths, per opening averaged over two runs. Also report clipped +/-100 cp differences, both repeats and bootstrap by ECO. For further testing require >=3 net opening equivalents, positive net in each repeat, positive clipped mean each depth and no major timing imbalance. No Elo claim.',
        timing='Flag CPU/wall below 90% or absolute deadline miss >30ms in any arm for sensitivity, retain all primary. No advance if either build median CPU/wall differs by >2 percentage points, >10% flagged openings, or clean-subset direction reverses.'))

