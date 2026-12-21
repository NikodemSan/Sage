"""Recount the primary result directly from raw root stage records, independently of edges.py."""
from pathlib import Path
import json,hashlib,gzip,csv,statistics
from collections import Counter
import chess,numpy as np
P=Path(__file__).resolve().parent
A=P.parent/'net4-product-decisions'
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def key(u):
    m=chess.Move.from_uci(u)
    def sq(j):return 21+8*chess.square_rank(j)+2*chess.square_rank(j)+chess.square_file(j)
    return sq(m.from_square)+(sq(m.to_square)<<7)+((m.promotion or 0)<<14)
def independent():
    inp=read(P/'lock.json')
    assert sha(P/'lock.json')=='cbfcd9cdc34995085cf344079e2bd251ff925965ce185001a635951dc2003fd9'
    digest=read(P/'matched.json')
    assert digest['lock']==sha(P/'lock.json')
    assert all(sha(A/p)==h for p,h in inp['inputs'].items())
    x=read(A/'extended.json')
    prices={(r['round'],r['ply']):r for r in x['prices']}
    assert x['excluded']==inp['excluded'] and len(prices)==124
    games=read(A/'games.json')
    targets=read(A/'replay-lock.json')['targets']
    checks=read(A/'replay-files.json')
    rows={}
    count=Counter()
    for g in games:
        i=g['round']
        if str(i) not in inp['targets']:continue
        p=P/'raw'/f'{i:03}.json'
        assert sha(p)==digest['files'][p.name]
        game=read(p)
        assert game['lock']==digest['lock']
        old=A/'replays'/f'{i:03}.json.gz'
        assert sha(old)==game['old']==checks[old.name]
        with gzip.open(old,'rb') as f:past=json.load(f)
        expected=max(inp['targets'][str(i)])
        timeline=[d for d in g['timeline'] if d['arm']=='trial' and not d['tablebase'] and d['ply']<=expected]
        assert len(timeline)==game['calls']
        assert sum(d['nodes'] for d in timeline)==game['nodes']
        count.update(calls=game['calls'],nodes=game['nodes'])
        for d,ref in zip(timeline,past['prefix'],strict=False):
            k=d['ply']
            assert ref['ok'] and ref['ply']==k and all(d[f]==v for f,v in ref['observed'].items())
            if (i,k) not in prices:continue
            p0=prices[(i,k)]
            t=targets[str(i)][str(k)]
            name=f'{i:03}-{k:03}'
            path=P/'raw'/(name+'.npz')
            z=game['traces'][name]
            assert sha(path)==digest['files'][path.name]==z['sha']
            assert z['decision']['sequence']==ref['sequence'] and z['decision']['observed']==ref['observed']==p0['old']
            assert z['state']['bytes']==(P/'states'/(name+'.arrays')).stat().st_size
            b=chess.Board(d['fen'])
            a=key(p0['alt'])
            assert p0['alt']==t['alt'] and t['played']==d['move']
            with np.load(path,allow_pickle=False) as raw:q=raw['rows']
            count.update(passes=len(z['passes']),positions=1,stages=len(q),state_bytes=z['state']['bytes'])
            allmoves={key(m.uci()) for m in b.legal_moves}
            successes=[(j,h) for j,h in enumerate(z['passes']) if not h['stop'] and h['alpha']<h['score']<h['beta']]
            assert len(successes)==d['depth']
            ends=np.cumsum([v['count'] for v in z['passes']])
            assert ends[-1]==len(q)
            mask=(1<<17)-1
            last=[]
            for j,h in successes[-4:]:
                r=q[ends[j]-h['count']:ends[j]]
                root=r[(r[:,0]==0)&(r[:,10]>=0)]
                assert set(root[:,1]&mask)==allmoves
                assert (h['best']&mask) in allmoves
                s=root[(root[:,1]&mask)==a]
                reduced=bool(s[:,11].max()<s[:,13].max())
                if reduced:assert len(s)==1 and s[-1,19]<=s[-1,8]
                last.append(reduced)
            assert h['end']==d['nodes'] and h['score']==d['score_cp'] and h['best']&mask==key(d['move'])
            idx=int(np.flatnonzero((r[:,0]==0)&((r[:,1]&mask)==key(d['move']))&(r[:,10]==2))[-1])
            reply=key(t['values']['played']['pv'][1])
            rr=r[(r[:,0]==32+36*idx)&((r[:,1]&mask)==reply)&(r[:,10]>=0)]
            rows[(i,k)]=dict(group='control' if p0['role']=='control' else 'recovered' if p0['recovered'] else 'persistent',
                reduced=reduced,last4=sum(last),rank=int(s[0,2]),nodes=int((s[:,18]-s[:,17]).sum()),pieces=len(b.piece_map()),
                played_tried=bool(len(rr)),played_matched=bool(r[idx,32]&mask==reply),
                alt_tt=bool(s[-1,21]==2))
    assert set(rows)==set(prices)
    assert count==digest['counts']
    return rows
def main():
    rows=independent()
    first=read(P/'results.json')
    assert all(sha(P/f)==h for f,h in first['digests'].items())
    with (P/'last-pass.tsv').open(encoding='utf8',newline='') as f:
        df=list(csv.DictReader(f,delimiter='\t'))
    assert len(df)==len(rows) and len({(x['game'],x['ply']) for x in df})==124
    for v in df:
        r=rows[(int(v['game']),int(v['ply']))]
        for k in ('group','pieces','rank','nodes','reduced'):assert str(r[k])==v[k],(k,r,v)
        assert int(v['reduced_last4'])==r['last4']
        assert (v['played_seen'] in ('wide','reduced','unreduced'))==r['played_tried']
        assert (v['played_best']==v['played_reply'])==r['played_matched']
        assert (v['alt_exit']=='TT')==r['alt_tt']
    summary={}
    for group in ('persistent','recovered','control'):
        items=[x for x in rows.values() if x['group']==group]
        c=dict(n=len(items),reduced_only=sum(x['reduced'] for x in items),reduced_many=sum(x['reduced'] and x['pieces']>=21 for x in items),
               all_four=sum(x['last4']==4 for x in items))
        assert all(first['groups'][group]['total'][k]==v for k,v in c.items())
        summary[group]=c
    s=summary['persistent']
    assert (s['reduced_only']>=17 and s['reduced_many']>=8)==first['permit_targeted_test']
    record=dict(verified=len(rows),recount=summary,raw=sha(P/'matched.json'),result=sha(P/'results.json'),audit=sha(P/'audit.py'))
    out=P/'audit.json'
    if not out.exists():out.open('x',encoding='utf8').write(json.dumps(record,indent=1,sort_keys=True)+'\n')
    assert read(out)==record
    print(record)
if __name__=='__main__':
    assert __debug__
    main()
