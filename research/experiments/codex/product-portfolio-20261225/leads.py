"""Descriptive score paths for archived paired games. No engine decisions generated."""
import csv
import ctypes
import gzip
import hashlib
import json
import os
from pathlib import Path
from collections import Counter
import statistics
import sys

ROOT=Path(__file__).resolve().parent
E=ROOT.parent
if not (E/'strategy-20261221').is_dir():
    E=E/'sage-public-research'/'research'/'experiments'/'codex'
LEVELS=(60,100,150,200)
WDL={'1-0':1,'0-1':-1,'1/2-1/2':0}


def one_lane():
    if os.name=='nt':
        k=ctypes.WinDLL('kernel32')
        assert k.SetPriorityClass(ctypes.c_void_p(-1),0x40)
        assert k.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<10))
    os.environ['OPENBLAS_NUM_THREADS']='1'
    os.environ['OMP_NUM_THREADS']='1'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def store(p,buf):
    if not p.exists():
        with p.open('xb') as f:
            f.write(buf)
    assert p.read_bytes()==buf


def save(name,obj):
    store(ROOT/name,(json.dumps(obj,sort_keys=True,allow_nan=False,indent=1)+'\n').encode())


def index():
    path=E/'strategy-20261221'/'matches.tsv'
    rows=list(csv.DictReader(path.open(encoding='utf8'),delimiter='\t'))
    yield from (d for d in rows if d['clock'] in ('10+0.1','120+0.5'))
    yield dict(trial='shared',reference='product',pgn_trial='trial',clock='10+0.1',
               games='600',W='108',D='380',L='112',group='product-shared-games-20261221')


def summarize_game(moves,g,label,tag):
    trial_white=g['white']==label
    assert label in (g['white'],g['black'])
    assert len(moves)==g['played'] and moves[0][0]==g['fen']
    assert all(row[3]==g['pair'] for row in moves)
    sign=1 if trial_white else -1
    y=WDL[g['result']]*sign
    lead={}
    path=[]
    own=0
    spent=[0.,0.]
    count=[0,0]
    for j,(fen,player,rep,pair,ms,ply) in enumerate(moves):
        pos=fen.split()
        assert ply==moves[0][5]+j and not rep['fallback']
        assert g['white' if pos[1]=='w' else 'black']==player
        assert (j==0 or moves[j-1][1]!=player)
        me=player==label
        arm=0 if me else 1
        assert ms>=0
        spent[arm]+=ms
        count[arm]+=1
        valid=(rep.get('depth') or 0)>0 and rep.get('score_cp') is not None and not rep.get('tablebase')
        cp=rep['score_cp']*(1 if me else -1) if valid else 0
        if valid:
            own+=1
        path.append(cp)
        if j>=3 and len(lead)<len(LEVELS):
            plus=min(path[-4:])
            minus=-max(path[-4:])
            for level in LEVELS:
                if str(level) in lead or max(plus,minus)<level:
                    continue
                leader=1 if plus>0 else -1
                lead[str(level)]=[leader,j+1,sum(x.isalpha() for x in pos[0]),ply//2+1]
    return dict(tag=tag,opening=g['fen'],game=g['pair'],trial_white=trial_white,
                y=y,termination=g['termination'],ply=len(moves),valid=own,
                spent=[round(x/1000,3) for x in spent],first=moves[0][2]['move'],leads=lead)


def extract(row,files):
    folder=E/row['group']
    paths=sorted(folder.rglob('match.jsonl*'))
    assert len(paths)==(12 if row['trial']=='shared' else 6)
    recovery=folder.with_name('net4-product1024-recovery')
    replace=row['trial']=='product-repaired'
    if replace:
        paths+=sorted(recovery.rglob('match.jsonl*'))
        assert len(paths)==12
    voids=[]
    fills=[]
    seen=[]
    trial=row['pgn_trial']
    for f in paths:
        files[f.relative_to(E).as_posix()]=sha(f)
        moves=[]
        with (gzip.open(f) if f.suffix=='.gz' else f.open('rb')) as stream:
            for ln in stream:
                item=json.loads(ln)
                event=item['event']
                if event=='move':
                    assert not item['failure'] or (replace and folder in f.parents)
                    moves.append((item['request']['fen'],item['engine'],item['response'],
                                  item['pair'],item['elapsed_ms'],item['ply']))
                elif event=='game':
                    if item['termination'] in ('wire_failure','init_failure'):
                        assert replace and folder in f.parents
                        voids.append((item['pair'],item['white'],item['fen']))
                        moves=[]
                        continue
                    if replace and recovery in f.parents:
                        fills.append((item['pair'],item['white'],item['fen']))
                    if trial in (item['white'],item['black']):
                        seen.append(summarize_game(moves,item,trial,row['trial']))
                    moves=[]
                elif event=='init':
                    assert item['accepted'] or (replace and folder in f.parents)
                else:
                    assert event=='setup',event
                    tm=item['timing']
                    assert (tm['initial_ms'],tm['increment_ms'])==(
                        (120000,500) if row['clock']=='120+0.5' else (10000,100))
        assert not moves
    if replace:
        assert len(voids)==len(fills)==98 and Counter(voids)==Counter(fills)
    seen.sort(key=lambda r:(r['opening'],r['trial_white']))
    assert len(seen)==int(row['games'])
    tally=Counter(r['y'] for r in seen)
    assert [tally[i] for i in (1,0,-1)]==[int(row[k]) for k in ('W','D','L')],(row,tally)
    for a,b in zip(seen[::2],seen[1::2],strict=True):
        assert a['opening']==b['opening'] and not a['trial_white'] and b['trial_white']
    return seen


def summary(games,level):
    r=dict(games=len(games),moves=sum(d['ply'] for d in games),scored=sum(d['valid'] for d in games),
           winner_margin=sum(d['y'] for d in games),
           different_first=sum(a['first']!=b['first'] for a,b in zip(games[::2],games[1::2],strict=True)))
    for sign,name in [(1,'trial'),(-1,'reference'),(0,'neither')]:
        take=[g for g in games if g['leads'].get(str(level),[0])[0]==sign]
        s=sign or 1
        z=[d['y']*s for d in take]
        obj=dict(n=len(take),w=z.count(1),d=z.count(0),l=z.count(-1),margin=sum(z))
        if sign and take:
            cases=[g['leads'][str(level)] for g in take]
            men=[c[2] for c in cases]
            obj.update(rate=sum(z)/len(z),median_ply=statistics.median(c[1] for c in cases),
                       median_move=statistics.median(c[3] for c in cases),median_pieces=statistics.median(men),
                       pieces=[sum(lo<=v<=hi for v in men) for lo,hi in ((2,12),(13,20),(21,28),(29,32))])
        r[name]=obj
    a,b=r['trial'],r['reference']
    if min(a['n'],b['n']):
        r['incidence']=(a['n']-b['n'])*(a['rate']+b['rate'])/2
        r['realisation']=(a['n']+b['n'])*(a['rate']-b['rate'])/2
        assert abs(r['incidence']+r['realisation']+r['neither']['margin']-r['winner_margin'])<1e-7
    return r


def main():
    assert __debug__
    one_lane()
    files={'strategy-20261221/matches.tsv':sha(E/'strategy-20261221'/'matches.tsv')}
    result={}
    raw=[]
    for row in index():
        seen=extract(row,files)
        raw.extend(seen)
        result[row['trial']]={str(level):summary(seen,level) for level in LEVELS}
        g=result[row['trial']]['100']
        print(row['trial'],g['games'],g['moves'],g['winner_margin'],
              [g[k]['n'] for k in ('trial','reference','neither')],
              [round(g.get(k,0),1) for k in ('incidence','realisation')],g['neither']['margin'],flush=True)
    data=b''.join((json.dumps(d,sort_keys=True,separators=(',',':'))+'\n').encode() for d in raw)
    p=ROOT/'paths.jsonl.gz'
    store(p,gzip.compress(data,compresslevel=6,mtime=0))
    save('leads.json',dict(script=sha(ROOT/'leads.py'),data=files,paths=sha(p),
        games=len(raw),moves=sum(r['ply'] for r in raw),scored=sum(r['valid'] for r in raw),groups=result))


if __name__=='__main__':
    main()
