"""Small descriptive decomposition of the existing two-budget screen."""
from pathlib import Path
import hashlib,json,gzip,os
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
from collections import Counter,defaultdict
import numpy as np
import chess
R=Path(__file__).resolve().parent
def load(p):
    p=R/p
    return p.read_bytes() if p.exists() else gzip.decompress(Path(str(p)+'.gz').read_bytes())
def read(p):return json.loads(load(p))
def sha(p):return hashlib.sha256(load(p)).hexdigest()
def run():
    assert sha('decisions.json')==read('verified.json')['sha']
    assert sha('games.json')==read('inventory.json')['games']
    src=read('games.json')
    groups=defaultdict(list)
    for g in src:groups[g['fen']].append(g)
    assert len(groups)==180
    pair={}
    for i,fen in enumerate(sorted(groups)):
        group=groups[fen]
        assert len(group)==2 and {g['white'] for g in group}=={'trial','control'}
        for g in group:pair[g['round']]=i
    data=read('decisions.json')
    reach=defaultdict(set)
    def band(d):
        return 'H' if d['pc']>=21 else ('M' if d['pc']>=9 else 'L')
    for x in data:reach[x['round']].add(band(x['decision']))
    shared={n for n,v in reach.items() if 'H' in v and 'M' in v}
    arrays=defaultdict(lambda:np.zeros((180,8),dtype=np.int64))
    targets=read('targets.json')
    for x in data:
        d=x['decision'];g=x['round'];b=band(d)
        board=chess.Board(d['fen'])
        assert chess.popcount(board.occupied)==d['pc'] and board.ply()==d['ply']
        legal=board.legal_moves.count()
        assert legal>=2
        if legal<20:br='2-19'
        elif legal<30:br='20-29'
        elif legal<40:br='30-39'
        else:br='40+'
        age='early' if d['own']<=20 else 'later'
        first=x['primary'] and targets[str(g)]['event']==d['ply']
        strong=not x['agreement'] and x['first']['strong']
        assert not strong or x['flag'] and x['selected']
        assert x['primary']==(strong and x['second']['strong'])
        a=(1,not x['agreement'],strong,x['primary'],first,x['flag'],int(d['before_ms']),int(d['elapsed_ms']))
        keys=['all',age,'choices/'+br,age+'/'+br,'source/'+x['source']]
        if abs(x['nom_cp'])<150:keys.append('near_level')
        if x['score']!=1:keys.append('nonwin')
        if g in shared:keys.append('shared_games')
        if not d['in_check'] and not d['capture'] and not d['check'] and not d['promotion']:keys.append('ordinary_quiet')
        for k in keys:arrays[k,b][pair[g]]+=a
    def summary(a):
        n,dis,strong,event,first,flags,ms,spent=map(int,a.sum(axis=0))
        return dict(n=n,dis=dis,strong=strong,event=event,first=first,flags=flags,
          disagreement=dis/n,strong_given_dis=strong/dis if dis else None,confirmed=event/strong if strong else None,
          events_per_1000=1000*event/n,per_1000_dis=1000*event/dis if dis else None,
          mean_clock_ms=ms/n,mean_spent_ms=spent/n,openings_with_event=int((a[:,3]>0).sum()))
    stats={}
    for (k,b),a in sorted(arrays.items()):stats.setdefault(k,{})[b]=summary(a)
    assert [stats['all'][b]['event'] for b in 'HML']==[70,28,2]
    assert sum(stats['all'][b]['strong'] for b in 'HML')==197
    assert sum(stats['all'][b]['first'] for b in 'HML')==65
    assert sum(stats['all'][b]['dis'] for b in 'HML')==8738
    cells={k:sum(int(t[b]['n']) for b in 'HM') for k,t in stats.items()
           if k.startswith(('early/','later/')) and all(t.get(b,{}).get('n',0)>=100 for b in 'HM')}
    weights={k:n/sum(cells.values()) for k,n in cells.items()}
    rng=np.random.default_rng(191239)
    draws=rng.multinomial(180,np.full(180,1/180),size=10000).astype(float)
    def pairgap(w,num=3,den=0):
        est={};bs={}
        for b in 'HM':
            est[b]=0;bs[b]=np.zeros(len(draws))
            for k,v in w.items():
                ar=arrays[k,b].astype(float)
                sums=ar.sum(0)
                est[b]+=v*1000*sums[num]/sums[den]
                nn=draws@ar[:,den]
                assert min(nn)>0
                bs[b]+=v*1000*(draws@ar[:,num])/nn
        return dict(per1000=est,diff=est['H']-est['M'],interval=np.quantile(bs['H']-bs['M'],[.025,.975]).tolist())
    comparisons={k:pairgap({k:1}) for k in ['all','early','later','near_level','nonwin','shared_games','ordinary_quiet']}
    comparisons['per_disagreement']=pairgap({'all':1},3,1)
    comparisons['per_call_first_only']=pairgap({'all':1},4,0)
    comparisons['standardized']=pairgap(weights)
    cover={b:sum(stats[k][b]['n'] for k in cells) for b in 'HM'}
    result=dict(files={k:sha(k) for k in ['decisions.json','games.json','inventory.json','verified.json','targets.json','material.py','MATERIAL-QUESTION.md']},stats=stats,comparisons=comparisons,cells=cells,weights=weights,coverage=cover,shared_games=len(shared),pairs=len(groups),numpy=np.__version__,chess=chess.__version__)
    out=R/'material.json'
    if out.exists():assert read(out.name)==result
    else:
        with out.open('x',encoding='utf-8',newline='\n') as f:json.dump(result,f,sort_keys=True,indent=2)
    for b,t in stats['all'].items():print(b,*[t[x] for x in ['n','dis','strong','event','first','openings_with_event']])
    print('common',cells,cover,len(shared))
    for k,x in comparisons.items():print(k,' '.join('%.2f'%v for v in [*x['per1000'].values(),x['diff'],*x['interval']]))
if __name__=='__main__':run()
