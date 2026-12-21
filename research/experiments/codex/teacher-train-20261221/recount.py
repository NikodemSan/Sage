"""No GPU or private training data needed. Recompute the predeclared decision."""
from pathlib import Path
import csv
import hashlib
import json
import numpy as np

R=Path(__file__).resolve().parent
ARMS=('original','t80')
NAMES=('parent',)+ARMS
BANDS={'all':(7,32),'21-28':(21,28),'7-20':(7,20),'29-32':(29,32)}


def sha(name):
    return hashlib.sha256((R/name).read_bytes()).hexdigest()


def read(name):
    return json.loads((R/name).read_bytes())


def records():
    with (R/'predictions.csv').open() as f:
        data=list(csv.DictReader(f))
    assert len(data)==3392 and len({(r['source'],r['frame'],r['index']) for r in data})==len(data)
    return {s:{k:np.array([int(r[k]) for r in data if r['source']==s],np.int64)
               for k in ['frame','index','pieces','judge',*NAMES]} for s in ('legacy',)+ARMS}


def results(x,lo,hi):
    ok=(x['pieces']>=lo)&(x['pieces']<=hi)
    y=np.clip(x['judge'][ok],-300,300)
    errors={k:np.abs(np.clip(x[k][ok],-300,300)-y) for k in NAMES}
    gains={a:errors['parent']-errors[a] for a in ARMS}
    gains['t80_vs_original']=errors['original']-errors['t80']
    frames=x['frame'][ok]
    assert np.unique(frames).tolist()==[1,3,5,7,9,11]
    stats={}
    boot={}
    for name,v in gains.items():
        sums=np.bincount(frames//2,weights=v,minlength=6)
        sizes=np.bincount(frames//2,minlength=6)
        stats[name]=dict(mean=float(v.mean()),by_frame=(sums/sizes).tolist())
        boot[name]=(sums,sizes)
    return dict(n=len(y),mae={k:float(v.mean()) for k,v in errors.items()},gain=stats,
                changed={a:int((x[a][ok]!=x['parent'][ok]).sum()) for a in ARMS}),boot


def main():
    end=read('completed.json')
    ev=read('evaluation.json')
    pre=read('preflight.json')
    assert end['lock']==sha('recipe.json') and ev['completed']==sha('completed.json')
    assert ev['predictions']==sha('predictions.csv') and ev['code']==sha('evaluate.py')
    assert read('recipe.json')['fit']==sha('fit.py')
    assert read('recipe.json')['preflight']==sha('preflight.json')
    assert end['replay']==sum(read(f'group-{g}.json')['active'] for g in range(3))
    assert ev['engines']['parent']['sha256']==pre['parent']
    for arm in ARMS:
        info=end['arms'][arm]
        assert info['step']==3096 and info['trace']==sha(arm+'-trace.json')
        trace=read(arm+'-trace.json')
        assert trace['lock']==end['lock'] and trace['arm']==arm
        i=0
        for record in trace['logs']:
            assert i==record['from_step'] and record['step']>i and np.isfinite(record['loss']).all()
            i=record['step']
        assert i==3096
        engine=ev['engines'][arm]
        assert engine['sha256']==info['export']['sha256']==sha(arm+'.npz')
        assert engine['exact']==3392 and engine['incremental']==sha(arm+'-incremental.json')
        inc=read(arm+'-incremental.json')
        assert inc['weights']==engine['sha256'] and inc['direct']['queries']==25541
    data=records()
    raw=data['legacy']
    assert len(raw['judge'])==837 and np.array_equal(raw['index'],np.arange(837))
    legacy={k:float(np.mean(np.abs(raw[k]-raw['judge']))) for k in NAMES}
    val={'parent':pre['validation'],**{a:end['arms'][a]['validation'] for a in ARMS}}
    out=dict(legacy_mae_unclipped=legacy,validation=val,held={})
    for band,(lo,hi) in BANDS.items():
        by_source={}
        paired={}
        rng=np.random.default_rng(21122603)
        for a in ARMS:
            r,b=results(data[a],lo,hi)
            by_source[a]=r
            z=rng.integers(0,6,size=(20000,6))
            for k,(s,n) in b.items():
                v=s[z].sum(1)/n[z].sum(1)
                paired[k]=paired.get(k,0)+v/2
        equal={k:sum(v['mae'][k] for v in by_source.values())/2 for k in NAMES}
        diff={k:dict(mean=sum(v['gain'][k]['mean'] for v in by_source.values())/2,
                     interval=np.quantile(v,[.025,.975]).tolist()) for k,v in paired.items()}
        out['held'][band]=dict(by_source=by_source,mae=equal,gain=diff)
        print(band,'mae',*[round(v,3) for v in equal.values()],
              'gain [parent-original, parent-t80, original-t80]',*[round(v['mean'],3) for v in diff.values()])
    flags={'validation':val['t80']<=1.03*val['parent'],
           'different':sum(x['changed']['t80'] for x in out['held']['all']['by_source'].values())>0}
    for band in BANDS:
        flags[band]=out['held'][band]['gain']['t80']['mean']>=(-1.5 if band=='all' else -3)
    out.update(criteria=flags,eligible=all(flags.values()))
    print('legacy',legacy,'validation',val,'eligible',out['eligible'])
    p=R/'results.json'
    b=(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    if p.exists():
        assert p.read_bytes()==b
    else:
        p.write_bytes(b)


if __name__=='__main__':
    main()
