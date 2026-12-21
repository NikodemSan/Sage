"""Independent move decoder and structural checks. No engine import."""
from pathlib import Path
from collections import defaultdict,Counter,namedtuple
from functools import lru_cache
import json,hashlib,gzip,chess,numpy as np
P=Path(__file__).resolve().parent
A=P.parent/'net4-product-decisions'
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def unpack(p):
    with gzip.open(p,'rb') as f:return json.load(f)
def dump(p,obj):
    buf=(json.dumps(obj,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if not p.exists():p.open('xb').write(buf)
    else:assert p.read_bytes()==buf,p
def bind(p,buf):
    if not p.exists():p.open('xb').write(buf)
    else:assert p.read_bytes()==buf
schema=read(P/'observer.json')
FIELDS=schema['fields']
EXIT=schema['exit']
STAGE=schema['stages']
Edge=namedtuple('Edge',FIELDS)
@lru_cache(maxsize=65536)
def uci(m):
    if not m:return ''
    def sq(k):
        r,f=divmod(k-21,10)
        assert 0<=r<8 and 0<=f<8,(m,r,f)
        return chr(97+f)+str(1+r)
    pr=(m>>14)&7
    assert pr in (0,2,3,4,5)
    return sq(m&127)+sq((m>>7)&127)+('nbrq'[pr-2] if pr else '')
def headers(trace):
    seq=trace['decision']['sequence']
    completed=[]
    offset=0
    prior=0
    for index,h in enumerate(trace['passes']):
        assert not h['stop'] and h['start']==prior and h['end']>prior and h['count']>0
        assert h['alpha']+1<h['beta'] and h['depth']==1+len(completed)
        prior=h['end']
        done=h['alpha']<h['score']<h['beta']
        if done:
            item=dict(depth=h['depth'],nodes=h['end'],score_cp=h['score'],move=uci(h['best']))
            assert item==seq[len(completed)],(index,h,item,seq[len(completed)])
            completed.append(item)
        yield index,offset,h,done
        offset+=h['count']
    assert completed==seq and done and seq[-1]==trace['decision']['observed']
def valid_stage(e):
    assert e.stage in (0,1,2) and not e.stop and e.n1>=e.n0
    assert e.newdepth==e.depth-1+e.ext
    assert e.requested==e.newdepth-(e.red if e.stage==0 else 0)
    assert e.stage!=0 or e.red>0
    assert e.rank!=1 or e.stage==2
    if e.stage==0:assert e.cut==1
def decode(h,rows,board,done):
    assert len(rows)==h['count'] and rows.shape==(h['count'],36)
    by_move=defaultdict(list)
    roots={}
    kids=defaultdict(list)
    spent=0
    for j,q in enumerate(rows.tolist()):
        e=Edge(*q)
        if e.parent:
            assert e.parent in roots and e.parent==latest
            p=roots[e.parent]
            assert p.exit==1 or p.exit==12
            assert p.n0<=e.n0<=p.n1
            if e.stage>=0:
                valid_stage(e)
                assert p.n0<=e.n1<=p.n1
            else:assert str(e.stage) in STAGE and e.stage!=-2
            kids[e.parent].append(e)
        else:
            if e.stage<0:
                assert e.stage==-3
                continue
            valid_stage(e)
            assert e.n0==h['start']+1+spent and h['end']>=e.n1
            spent+=e.n1-e.n0
            assert e.exit>0 and e.exit<len(EXIT)
            if e.exit==2:
                assert e.ttdepth>=e.indepth and e.flag in (1,2,3) and e.result==-e.ttscore
            if e.exit==1:assert e.result==-e.bestscore
            if e.exit in (1,2,3,4,5,6,7,12):assert e.indepth==e.requested+e.check
            latest=32+36*j
            roots[latest]=e
            move=uci(e.m)
            by_move[move].append((latest,e))
            assert e.rank==len(by_move)
    assert spent==h['end']-h['start']-1
    legal={m.uci() for m in board.legal_moves}
    assert set(by_move)<=legal
    if done:
        assert set(by_move)==legal,(legal-set(by_move),h)
        assert uci(h['best']) in by_move
        best=by_move[uci(h['best'])][-1][1]
        assert best.stage==2 and best.result==h['score']
    for u,items in by_move.items():
        chain=[e.stage for _,e in items]
        assert chain in ([2],[1],[0],[0,1],[0,1,2],[1,2]),chain
        for q,e in items:
            if e!=items[-1][1]:assert e.result>e.alpha
            elif e.stage==0:assert e.result<=e.alpha
            elif e.stage==1:assert e.result<=e.alpha or e.result>=e.beta
    return by_move,kids
def detail(u,moves,kids,reply=None):
    calls=moves[u]
    idx,e=calls[-1]
    stages=[v.stage for _,v in calls]
    total=sum(v.n1-v.n0 for _,v in calls)
    child=kids[idx]
    status='no_line'
    match=None
    parts=[]
    if reply:
        if e.exit!=1:status=EXIT[e.exit]
        else:
            matching=[v for v in child if uci(v.m)==reply]
            if not matching:
                assert e.result<=e.alpha and e.best and uci(e.best)!=reply,(e,reply)
                status='cut_before'
            else:
                match=matching[-1]
                parts=[v.stage for v in matching]
                assert match.stage not in (-2,-3), (match,u,reply)
                status=STAGE[str(match.stage)]
                if match.stage==0:assert match.result<=match.alpha
    return dict(move=u,rank=e.rank,order=e.scoremove,history=e.hist,quiet=bool(e.quiet),check=bool(e.check),tt=uci(e.parenttt),
         alpha=e.alpha,beta=e.beta,result=e.result,margin=e.alpha-e.result,nodes=total,
         n0=calls[0][1].n0,n1=e.n1,stages=stages,reduced_only=stages==[0],reduction=e.red,normal=e.newdepth,
         requested=e.requested,entry=e.indepth,effective=e.afteriir,exit=EXIT[e.exit],
         tt_child=uci(e.ttmove),tt_depth=e.ttdepth,tt_score=e.ttscore,tt_flag=e.flag,tt_ext=e.ttext,
         raw=e.raw,corrected=e.corrected,static=e.static,reply=reply,reply_status=status,
         best_reply=uci(e.best),reply_stages=parts,reply_tries=sum(v.stage>=0 for v in child),
         reply_nodes=sum(v.n1-v.n0 for v in child if reply and v.stage>=0 and uci(v.m)==reply),
         reply_info=match._asdict() if match else None)
def examined(trace,case,game,replay,t):
    i,k=case['round'],case['ply']
    name=f'{i:03}-{k:03}'
    path=P/'raw'/(name+'.npz')
    assert sha(path)==trace['sha']
    b=chess.Board(game['fen'])
    for d in game['timeline']:
        assert b.ply()==d['ply']
        if d['ply']==k:break
        b.push_uci(d['move'])
    assert d['ply']==k and b.fen()==d['fen'] and d['move']==t['played']==case['old']['move']
    assert case['old']==trace['decision']['observed'] and case['alt']==t['alt'] and t['role']==case['role']
    orig=next(r for r in replay['prefix'] if r['ply']==k)
    assert dict(trace['decision'],ply=k,ok=True)==orig
    assert trace['state']['generation']==(orig['generation']-1)%256
    spec={}
    for branch in ('played','alt'):
        line=t['values'][branch]['pv']
        bb=b.copy()
        assert line[0]==t[branch] and len(line)>=2
        bb.push_uci(line[0])
        bb.push_uci(line[1])
        spec[branch]=(line[0],line[1])
    extra=case['new']['move']
    assert b.parse_uci(extra)
    if extra not in (t['alt'],t['played']):spec['other']=(extra,None)
    with np.load(path,allow_pickle=False) as z:matrix=z['rows']
    results=[]
    for j,off,h,done in headers(trace):
        moves,kids=decode(h,matrix[off:off+h['count']],b,done)
        if not done:continue
        trials={m:detail(u,moves,kids,v) for m,(u,v) in spec.items()}
        results.append(dict(pass_index=j,header=h,leader=uci(h['best']),legal=len(moves),
            reduced_only=sum(v[-1][1].stage==0 for v in moves.values()),**trials))
    assert len(matrix)==off+h['count'] and results[-1]['leader']==t['played'] and len(results)==d['depth']
    return dict(name=name,round=i,ply=k,pieces=b.occupied.bit_count(),own=d['own'],fen=d['fen'],role=t['role'],
        game_score=case['score'],triple=extra,recovered=case['recovered'],reversed=case['reversed'],
        gap=t['values']['delta2k'],cp=t['values']['cp'],calls=len(trace['passes']),iterations=results)

