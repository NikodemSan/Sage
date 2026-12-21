"""Integer parity, regression corpus and validation gate. System Python 3.14."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile

R=Path(__file__).resolve().parent
D=R.parent
B=D/'net4-teacher-train'
P=D/'net4-product1024'
FIT=R/'fit'
BASE='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
PINS={'config.py':'07ac2a62438c94218ecd60dcccf06edb0f4b7b2ec1788a92cb24fa21dc8c90d3',
      'evaluate.py':'326af08a048f96124db96f1b180ad818f5afe202626a617b003349fe2f6bcd94',
      'predictions.csv':'5dc24356cff665b2a60354a13e36e40291d6989084949305443b9ea3b3333a4e'}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def emit(p,x):
    if isinstance(x,dict):
        x=(json.dumps(x,allow_nan=False,sort_keys=True,indent=2)+'\n').encode()
    if not p.exists():
        p.write_bytes(x)
    assert p.read_bytes()==x


def active(q,ev,path,zb,ze,rows,enc):
    z=dict(np.load(path,allow_pickle=False))
    seen=np.array(list(ev.active(path,rows,z,zb,ze)),dtype=np.int64)
    weights=z['w2'].reshape(8,-1).astype(np.int64)
    expected=q.compute(enc,z['w1'],weights,z['mg'],z['eg'],np.array([0,1,1,2,4,0]*2),
                       np.array([100,320,330,500,900,0]*2),1)
    assert np.array_equal(seen,expected)
    return seen


def deltas(path):
    prev=sys.argv
    with tempfile.TemporaryDirectory(dir=R) as wd:
        temp=Path(wd)/'checks.json'
        try:
            sys.argv=[str(P/'deltas.py'),str(path),str(temp)]
            runpy.run_path(sys.argv[0],run_name='__main__')
        finally:
            sys.argv=prev
        data=load(temp)
        assert data['direct']['queries']==25541 and data['weights']==sha(path)
        assert data['compared']['legal']==23859
        return data


def main(dry):
    for k,h in PINS.items():
        assert sha(B/k)==h
    sys.path.insert(0,str(B))
    import evaluate as ev
    from panel import quality
    assert Path(ev.__file__)==B/'evaluate.py' and ev.MODEL==P and ev.WEIGHTS==BASE
    for n,h in ev.PINS.items():
        assert sha(P/n)==h,n
    sys.path.insert(0,str(P))
    import zboard as zb
    import zeval as ze
    assert Path(zb.__file__)==P/'zboard.py' and Path(ze.__file__)==P/'zeval.py'
    q=quality()
    rows=ev.panel()
    enc=np.array([q.encode(x['fen']) for x in rows],np.int16)
    counts=np.count_nonzero(enc[:,:32]!=768,axis=1)
    parent=P/'fast/run-4/epoch-4.npz'
    assert sha(parent)==BASE and len(rows)==3392
    old=active(q,ev,parent,zb,ze,rows,enc)
    with (B/'predictions.csv').open() as f:
        ref=list(csv.DictReader(f))
    keys=['source','frame','index','pieces','judge','parent']
    for r,a,b,c in zip(rows,ref,old,counts,strict=True):
        r.update(parent=int(b),pieces=int(c))
        assert all(str(r[k])==a[k] for k in keys)
    if dry:
        print('Control matched on all',len(old),'boards')
        return
    done=load(R/'completed.json')
    assert done['code']==sha(R/'verify_fit.py') and done['steps']==198144
    assert done['checks']==sha(R/'checks.json') and done['status']==sha(FIT/'status.json')
    candidate=FIT/'epoch-4.npz'
    assert sha(candidate)==done['exports']['epoch-4.npz']['sha256']!=BASE
    current=active(q,ev,candidate,zb,ze,rows,enc)
    raw=np.array([r['judge'] for r in rows],dtype=np.int64)
    mae=float(np.mean(abs(raw[:837]-current[:837])))
    assert mae==load(FIT/'status.json')['engine_check']['mae']
    inc=deltas(candidate)
    emit(R/'incremental.json',inc)
    s=io.StringIO(newline='')
    writer=csv.DictWriter(s,fieldnames=keys+['shared'],extrasaction='ignore',lineterminator='\n')
    writer.writeheader()
    for r,v in zip(rows,current,strict=True):
        writer.writerow(dict(**r,shared=int(v)))
    emit(R/'predictions.csv',s.getvalue().encode())
    val=done['validation']
    assert val['reference']==.002086855238303542 and val['shared']==done['history'][-1]
    assert val['passes']==(val['shared']<=1.03*val['reference'])
    result=dict(trial=sha(candidate),control=BASE,old_exact=len(old),trial_exact=len(current),
                original_pins=ev.PINS,survey_pins=PINS,predictions=sha(R/'predictions.csv'),
                incremental=sha(R/'incremental.json'),completed=sha(R/'completed.json'),
                code=sha(R/'verify_eval.py'),eligible=val['passes'])
    emit(R/'gate.json',result)
    print('Integer oracle agreement',len(current),'MAE 837',mae,'Eligible',result['eligible'])


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['control'])
    for name in ('OMP_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
        os.environ[name]='1'
    import numpy as np
    main(sys.argv[1:]==['control'])
