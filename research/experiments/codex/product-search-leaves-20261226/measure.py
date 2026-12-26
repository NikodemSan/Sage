"""Verify path attribution and compute paired frame intervals from portable records."""
from build import R, INPUT, PROBES, QUALITY, read, sha, save
from worker import unpack, pack
import os, collections
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[key]='1'
import chess
import numpy as np

def check_grade(fen,grades):
    for key,n in [('lo',120000),('hi',500000)]:
        b=chess.Board(fen)
        v=grades[key]
        assert v['nodes']>=n or v['mate'] is not None
        assert isinstance(v['cp'],int) and abs(v['cp'])<=30000
        for u in v['pv']:b.push_uci(u)

def select():
    assert sha(INPUT/'probes.json')==PROBES and sha(INPUT/'quality/ok.json')==QUALITY
    probes=read(INPUT/'probes.json')
    hashes=read(INPUT/'quality/ok.json')
    observed=unpack(R/'observed.jsonl.gz')
    original=unpack(R/'original.jsonl.gz')
    assert len(observed)==len(original)==3072 and len(probes)==1536
    envs=[read(R/(n+'.json')) for n in ('original','observed')]
    for e in envs:
        del e['kind'],e['logical_cpu']
    assert envs[0]==envs[1] and envs[0]['tt']==23
    idx=[]
    losses=collections.Counter()
    counts=collections.Counter()
    n_paths=0
    for i,q in enumerate(probes):
        assert i==q['i'] and 10<=q['child'][1][1]-q['child'][0][1]<=180
        f=INPUT/'quality'/f'{i:04d}.json'
        assert sha(f)==hashes[f.name]
        base=read(f)
        assert base['input']==q and len(base['result'])==2
        reasons=set()
        for j in range(2):
            t=observed[2*i+j].copy()
            leaf=t.pop('leaf',None)
            assert t==original[2*i+j] and (t['i'],t['j'])==(i,j)
            b=chess.Board(q['fen'])
            assert b.turn==q['white'] and len(b.piece_map())==q['pieces']
            b.push_uci(q['child'][j][2])
            assert b.fen()==q['child'][j][0]==t['fen']
            check_grade(t['fen'],base['result'][j])
            assert not t['stats']['stop'] and b.parse_uci(t['ret'][0])
            if t['forced']:
                assert leaf is None
                reasons.add('forced')
                continue
            assert t['ret'][2]==2 and len(t['it'])==2 and t['it'][-1][1:3]==t['ret'][:2]
            assert t['sinfo'][0]==t['stats']['nodes']==t['it'][-1][-1]
            if leaf is None:
                reasons.add('unbacked')
                continue
            n_paths+=1
            path=leaf['path']
            assert path[0]==t['ret'][0] and 0<=leaf['nq']<=len(path)-2
            for u in path:b.push_uci(u)
            assert b.fen()==leaf['fen'] and b.is_valid() and not b.is_check()
            assert t['ret'][1]==(-1)**len(path)*leaf['corrected']
            if len(b.piece_map())<7:reasons.add('few_pieces')
            if b.is_game_over():reasons.add('terminal')
        if reasons:losses['+'.join(sorted(reasons))]+=1
        else:
            idx.append(i)
            counts[q['frame']]+=1
    out=dict(indices=idx,losses=dict(losses),counts={str(k):v for k,v in counts.items()},
             original=sha(R/'original.jsonl.gz'),observed=sha(R/'observed.jsonl.gz'),
             paths=n_paths,compared=len(observed),nodes=sum(x['stats']['nodes'] for x in original))
    save(R/'eligible.json',out)
    return out

def assemble(target):
    rows=[]
    probes=read(INPUT/'probes.json')
    obs=unpack(R/'observed.jsonl.gz')
    grades={}
    for k in range(6):
        lane=unpack(R/f'grade-{k}.jsonl.gz')
        assert [(g['i'],g['j']) for g in lane]==[(i,j) for i in target['indices'][k::6] for j in range(2)]
        grades.update({(g['i'],g['j']):g for g in lane})
    assert len(grades)==2*len(target['indices'])
    for i in target['indices']:
        q=probes[i]
        prior=read(INPUT/'quality'/f'{i:04d}.json')
        for j in range(2):
            b=obs[2*i+j]
            a=grades[i,j]
            leaf=b['leaf']
            c=prior['result'][j]
            assert a['fen']==leaf['fen']
            check_grade(a['fen'],a)
            z=(-1)**len(leaf['path'])
            assert z==(1 if chess.Board(b['fen']).turn==chess.Board(a['fen']).turn else -1)
            rows.append(dict(i=i,j=j,frame=q['frame'],pieces=q['pieces'],white=int(q['white']),
                  x=b['ret'][1],r=leaf['raw']*z,s=b['static'],y=q['child'][j][1],
                  c_lo=c['lo']['cp'],c_hi=c['hi']['cp'],t_lo=z*a['lo']['cp'],t_hi=z*a['hi']['cp'],
                  ply=len(leaf['path']),nq=leaf['nq'],reply=int(b['ret'][0]==q['child'][j][3]),
                  sf_reply=int(c['hi']['pv'][:1]==[b['ret'][0]]),nodes=b['stats']['nodes']))
    pack(R/'comparisons.jsonl.gz',rows)
    return rows

def gap(a):
    return a[:,1]-a[:,0]

def loss(p,t):
    return dict(gap=np.minimum(abs(gap(p)-gap(t)),300.),
                individual=np.minimum(abs(p-t),300.).mean(1),
                cost=np.minimum(abs(gap(t)),300.)*(1.-np.sign(gap(p))*np.sign(gap(t)))*.5)

def stats(m,labels,mask):
    a=np.stack([v[mask] for v in m.values()],axis=1)
    ids=labels[mask]
    frames,ix=np.unique(ids,return_inverse=True)
    counts=np.bincount(ix)
    sums=np.zeros((len(frames),a.shape[1]))
    np.add.at(sums,ix,a)
    rng=np.random.default_rng(261226)
    weights=rng.multinomial(len(frames),[1/len(frames)]*len(frames),size=20000)
    bs=(weights @ sums)/(weights @ counts)[:,None]
    lo,hi=np.quantile(bs,[.025,.975],axis=0)
    return dict(pairs=len(a),frames=len(frames),metrics={k:[round(float(x),6) for x in v]
        for k,v in zip(m,zip(a.mean(0),lo,hi),strict=True)})

def panels(rows):
    a={k:np.array([v[k] for v in rows],dtype=float).reshape(-1,2) for k in rows[0]}
    x,r,s,y=(a[k] for k in ('x','r','s','y'))
    assert (a['i'][:,0]==a['i'][:,1]).all() and (a['j']==np.array([0,1])).all()
    assert (gap(y)>=10).all() and (gap(y)<=180).all()
    d=(y-x)*.25
    direct=(y-s)*.25
    out={}
    crowded=((a['pieces'][:,0]>=21)&(a['pieces'][:,0]<=28))
    for ref in ('hi','lo'):
        c,t=a['c_'+ref],a['t_'+ref]
        metrics={}
        for name,base,end,truth in [('leaf',r,r+d,t),('child',x,x+d,c),('direct',s,s+direct,c)]:
            b=loss(base,truth)
            u=loss(end,truth)
            for k in b:
                metrics[name+'_'+k]=b[k]
                metrics[name+'_'+k+'_gain']=b[k]-u[k]
        for k,p in [('transfer',r+direct),('shrink',r-.25*x)]:
            metrics['beat_'+k]=loss(p,t)['gap']-loss(r+d,t)['gap']
        metrics['teacher_line_gap_error']=loss(c,t)['gap']
        metrics['archive_leaf_gap_error']=loss(y,t)['gap']
        metrics['leaf_regressed']=(metrics['leaf_gap_gain']<0).astype(float)
        metrics['leaf_improved']=(metrics['leaf_gap_gain']>0).astype(float)
        metrics['child_leaf_opposed']=(gap(c)*gap(t)<0).astype(float)
        metrics['changes_choice']=(np.sign(gap(x))!=np.sign(gap(x+d))).astype(float)
        for tag,mask in [('all',np.ones(len(x),bool)),('crowded',crowded),('other',~crowded),
                         ('two_plies',(a['ply']==2).all(1)),('longer',(a['ply']>2).any(1))]:
            if mask.any():out[ref+'_'+tag]=stats(metrics,a['frame'][:,0],mask)
    hi=out['hi_all']['metrics']
    tests={'coverage':len(x)>=1536*.85 and out['hi_all']['frames']==16,
           'transfer':hi['beat_transfer'][1]>0,'shrink':hi['beat_shrink'][0]>0}
    for z in ('leaf','child'):
        key=z+'_gap_gain'
        tests[z+'_primary']=hi[key][0]>=1 and hi[key][1]>0
        tests[z+'_individual']=hi[z+'_individual_gain'][0]>=0
        tests[z+'_crowded']=out['hi_crowded']['metrics'][key][0]>0
        tests[z+'_sensitivity']=out['lo_all']['metrics'][key][0]>0
    dist=collections.Counter(int(u) for u in a['ply'].ravel())
    return dict(n=len(x),passed=all(tests.values()),tests=tests,panels=out,
                path_lengths={str(k):v for k,v in dist.items()},
                means={k:float(a[k].mean()) for k in ('nq','ply','nodes','reply','sf_reply')},
                q_moves=int((a['nq']>0).sum()),corrected=int((r!=x).sum()))

def evaluate():
    target=select()
    rows=assemble(target)
    result=panels(rows)
    files=sorted(list(R.glob('*.jsonl.gz'))+[R/(k+'.json') for k in ['inputs','eligible','observed','original']+[f'grade-{i}' for i in range(6)]])
    result['files']={f.name:sha(f) for f in files}
    save(R/'results.json',result)
    print(result['tests'],flush=True)
    print({k:v for k,v in result['panels']['hi_all']['metrics'].items() if k.endswith('gain') or k.startswith('beat')},flush=True)

if __name__=='__main__':evaluate()
