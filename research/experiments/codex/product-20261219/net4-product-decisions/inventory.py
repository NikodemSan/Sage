"""Immutable decision ledger for the old Product recovery panel only."""
import hashlib, json, math, os, sys, platform
from collections import Counter
from pathlib import Path
import chess
R = Path(__file__).resolve().parent
D = R.parent
G = D / "net4-product1024-recovery"
O = D / "net4-product1024-confirmation/evidence"
A = D / "net4-product-search-audit"
CPUS = (0,2,4,6,8,10)
NET = dict(trial="b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2",
           control="04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982")
SF = D / 'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
HELD = {
  G/'rounds.json':"b3b71df08c3013439a4c045e0511d024ab04819bc0c1c3b9d124897a5e860783",
  G/'combined.json':"2ee8f5b9ff1ea7575517a4b500437795b9c9c0ec0e5a70191cc576567d98aaa6",
  G/'evidence/plan.json':"87df5cb93487dd1c6c3ce9e63e93bdcea1e47e8354c61fe1bc1f31e54289b69b",
  O/'plan.json':"37d945f51baeadf04d062b00e4ad4867f071394e910d6d94ee25476e5690432d",
  SF:"c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911",
  A/'screen.py':"3f0d281ae852814729f2cffb480b99707714873397b3694be126de76f5ace52b",
  A/'build.py':"f329c71791c53e3f24bbf3166f30e57642cd325c83f5911581ca9f6ed2d1af3b"}
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def read(p): return json.loads(p.read_bytes())
def store(p,obj):
    if p.exists():
        assert read(p)==obj, str(p)
        return
    tmp=p.with_suffix(p.suffix+f'.{os.getpid()}.tmp')
    with tmp.open("x",encoding="utf8",newline="\n") as f:
        json.dump(obj,f,separators=(',',':'),sort_keys=True,allow_nan=False)
        f.write("\n")
    tmp.rename(p)
def files():
    paths=dict(HELD)
    for key,root,verify in (('original',O,G/'original'),('supplement',G/'evidence',G/'evidence')):
        assert read(root/'plan.json')['weights']==NET
        for cpu in CPUS:
            n='cpu'+str(cpu)
            v=verify/n/'verification.json'
            j=root/n/'match.jsonl'
            paths[v]=sha(v)
            paths[j]=read(v)['hashes']['match.jsonl']
    for p in (R/'PLAN.md', R/'inventory.py'):paths[p]=sha(p)
    for p,h in paths.items():assert sha(p)==h,p
    return {p.relative_to(D).as_posix():h for p,h in paths.items()}
def all_games():
    source=read(G/'rounds.json')
    assert [g['round'] for g in source]==list(range(1,361))
    assert Counter(g['source_run'] for g in source)=={'original':262,'supplement':98}
    games=[]
    for key,root,verify in (('original',O,G/'original'),('supplement',G/'evidence',G/'evidence')):
        for cpu in CPUS:
            expected={g['round']:g for g in source if g['cpu']==cpu and g['source_run']==key}
            log={n:[] for n in expected}
            n='cpu'+str(cpu)
            for g in read(verify/n/'verification.json')['games']:
                if g['round'] in expected:
                    assert all(expected[g['round']][k]==v for k,v in g.items())
            with (root/n/'match.jsonl').open(encoding='utf8') as f:
                for s in f:
                    x=json.loads(s)
                    if x.get('pair') in log and x['event'] in ('move','game'):
                        log[x['pair']].append(x)
            for i,g in expected.items():
                b=chess.Board(g['fen']); assert b.ply()==16 and b.is_valid()
                clocks=dict.fromkeys(('white','black'),120000.)
                game=dict(g,timeline=[])
                k=0
                for x in log[i][:-1]:
                    c='white' if b.turn else 'black'
                    assert x['event']=='move' and not x['failure'] and x['ply']==b.ply() and x['engine']==g[c]
                    assert x['side']==c and x['before_ms']==clocks[c]
                    assert x['request']==dict(fen=b.fen(),time_left_ms=int(clocks[c]))
                    assert 0<=x['elapsed_ms']<=clocks[c]
                    assert math.isclose(x['after_ms'],clocks[c]+500-x['elapsed_ms'],abs_tol=1e-7,rel_tol=1e-12)
                    clocks[c]=x['after_ms']
                    v=x['response']
                    assert not v['fallback'] and not b.is_game_over()
                    m=b.parse_uci(v['move'])
                    d=dict(v,arm=g[c],ply=b.ply(),before_ms=x['before_ms'],elapsed_ms=x['elapsed_ms'])
                    if g[c]=='trial':
                        k+=1
                        forced=b.legal_moves.count()==1
                        d.update(fen=b.fen(),pc=chess.popcount(b.occupied),forced=forced,own=k,
                                 eligible=not forced and not v['tablebase'],in_check=b.is_check(),
                                 capture=b.is_capture(m),check=b.gives_check(m),promotion=bool(m.promotion),
                                 repeat=b.is_repetition(2))
                    b.push(m)
                    if g[c]=='trial':
                        d.update(draw3=b.is_repetition(3),draw50=b.is_fifty_moves(),repeat2=b.is_repetition(2))
                    game['timeline'].append(d)
                last=log[i][-1]
                assert last['event']=='game' and last['absolute_ply']==b.ply() and last['played']==len(b.move_stack)
                assert last['result']==g['result'] and last['termination']==g['termination']
                assert k==g['metrics']['trial']['calls']
                games.append(game)
    return sorted(games,key=lambda g:g['round'])
def roots(g):
    b=chess.Board(g['fen'])
    for d in g['timeline']:
        if d['arm']=='trial' and d['eligible']:
            assert b.fen()==d['fen'] and b.ply()==d['ply']
            yield b,d
        b.push_uci(d['move'])
def validate():
    h=read(R/'inventory.json')
    for name,digest in h['files'].items(): assert sha(D/name)==digest,name
    assert sha(R/'games.json')==h['games']
    return read(R/'games.json')
def main():
    assert __debug__
    pinned=files()
    games=all_games()
    assert len(games)==360 and sum(len(g['timeline']) for g in games)==42470
    rows=[d for g in games for d in g['timeline'] if d['arm']=='trial']
    assert len(rows)==21244 and sum(d['tablebase'] for d in rows)==489
    stats={k:sum(d[k] for d in rows) for k in ('eligible','tablebase','forced','draw3','draw50')}
    stats['both']=sum(d['tablebase'] and d['forced'] for d in rows)
    store(R/'games.json',games)
    store(R/'inventory.json',dict(stats=stats,games=sha(R/'games.json'),files=pinned,
        python=sys.version,chess=chess.__version__,os=platform.platform()))
    print(stats,sha(R/'inventory.json'))
if __name__=='__main__':main()
