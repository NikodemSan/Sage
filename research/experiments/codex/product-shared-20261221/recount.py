"""Recalculate the offline comparison from the public deliverable without CUDA."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np


R=Path(__file__).resolve().parent


def artifact(name):
    return R/name if (R/name).exists() else R/'fit'/name


def sha(name):
    return hashlib.sha256(artifact(name).read_bytes()).hexdigest()


def read(name):
    return json.loads(artifact(name).read_bytes())


def summarize():
    end=read('completed.json')
    ev=read('gate.json')
    chk=read('checks.json')
    assert chk['checks_passed'] and all(sha(n)==h for n,h in chk['inputs'].items())
    assert end['code']==sha('verify_fit.py') and end['checks']==sha('checks.json')
    assert end['status']==sha('status.json') and end['steps']==198144
    assert end['lock']=='product-shared-'+sha('checks.json')
    for k,v in end['exports'].items():
        assert v['lock']==end['lock'] and v['abs_bound']<32767
        if k=='epoch-4.npz' or artifact(k).is_file():
            assert sha(k)==v['sha256']
    assert ev['code']==sha('verify_eval.py') and ev['completed']==sha('completed.json')
    assert ev['trial']==sha('epoch-4.npz') and ev['control']==read('alignment.json')['hash']
    assert ev['predictions']==sha('predictions.csv') and ev['incremental']==sha('incremental.json')
    assert ev['old_exact']==ev['trial_exact']==3392
    dyn=read('incremental.json')
    assert dyn['weights']==ev['trial'] and dyn['compared']['legal']==23859 and dyn['direct']['queries']==25541
    with (R/'predictions.csv').open() as f:
        rows=list(csv.DictReader(f))
    assert len(set((x['source'],x['frame'],x['index']) for x in rows))==len(rows)==3392
    assert len([x for x in rows if x['source']=='legacy'])==837
    out={}
    names=['parent','shared']
    for band,lo,hi in [('all',7,32),('21-28',21,28),('7-20',7,20),('29-32',29,32)]:
        held={}
        draws=np.zeros(20000)
        rng=np.random.default_rng(21122603)
        for key in ['legacy','original','t80']:
            x=[r for r in rows if r['source']==key and lo<=int(r['pieces'])<=hi]
            vals=np.array([[int(r[k]) for k in ('judge',*names)] for r in x])
            if key!='legacy':
                vals=np.clip(vals,-300,300)
            ae=np.abs(vals[:,1:]-vals[:,:1])
            stats=dict(n=len(x),mae=dict(zip(names,ae.mean(axis=0).tolist(),strict=True)),
                       gain=float((ae[:,0]-ae[:,1]).mean()))
            held[key]=stats
            if key=='legacy':
                continue
            frame=np.array([int(r['frame']) for r in x])
            assert np.unique(frame).tolist()==[1,3,5,7,9,11]
            sums=np.bincount(frame//2,weights=ae[:,0]-ae[:,1],minlength=6)
            sizes=np.bincount(frame//2,minlength=6)
            sample=rng.integers(0,6,size=(len(draws),6))
            draws+=.5*sums[sample].sum(1)/sizes[sample].sum(1)
            stats['gain_by_window']=(sums/sizes).tolist()
        means={n:sum(held[k]['mae'][n] for k in ['original','t80'])/2 for n in names}
        held['equal_weight']=dict(mae=means,gain=means['parent']-means['shared'],
                                  window_ci=np.quantile(draws,[.025,.975]).tolist())
        out[band]=held
    assert out['all']['legacy']['mae']['parent']==43.33452807646356
    assert out['all']['legacy']['mae']['shared']==read('status.json')['engine_check']['mae']
    val=end['validation']
    assert val['reference']==.002086855238303542 and val['shared']==end['history'][-1]
    assert ev['eligible']==val['passes']==(val['shared']<=1.03*val['reference'])
    return dict(validation=val,eligible=ev['eligible'],mae=out)


if __name__=='__main__':
    assert __debug__
    obj=summarize()
    p=R/'assessment.json'
    if p.exists():
        assert read(p.name)==obj
    else:
        p.write_bytes((json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n').encode())
    print(obj['validation'])
    for k,v in obj['mae'].items():
        print(k,v['equal_weight'],v['legacy']['mae'])
