"""Re-run the original verifier on all logs, read-only. Output belongs to a separate audit."""
from pathlib import Path
from collections import Counter
import json,os,subprocess,hashlib,sys,datetime,platform
R=Path(__file__).resolve().parent
F=R.parent/'net4-product1024-confirmation'
E=F/'evidence'
O=R/'original'
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,data):
    with p.open('x',encoding='utf8',newline='\n') as h:json.dump(data,h,indent=1,sort_keys=True)
ORIG='37d945f51baeadf04d062b00e4ad4867f071394e910d6d94ee25476e5690432d'
def verify_first():
    p=read(E/'plan.json')
    assert sha(E/'plan.json')==read(E/'launch-verification.json')['plan_sha256']==ORIG
    assert read(E/'job-status.json')['status']=='failed' and not (E/'SUMMARY.json').exists()
    for k,v in p['harness'].items():assert sha(F/k)==v
    O.mkdir(exist_ok=True)
    if not (O/'plan.json').exists():(O/'plan.json').write_bytes((E/'plan.json').read_bytes())
    assert sha(O/'plan.json')==ORIG
    failures={}; metrics={}; schedule={}; files={}
    env={**os.environ,**dict.fromkeys(('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','OMP_NUM_THREADS'),'1')}
    for k in p['lanes']:
        lane=O/f'cpu{k}'
        lane.mkdir(exist_ok=True)
        name=lane/'verification.json'
        if not name.exists():
            result=subprocess.check_output([sys.executable,'-B',str(F/'runner.py'),'verify',str(F/'engines'),str(E),str(k)],cwd=F,env=env)
            json.loads(result)
            with name.open('xb') as f:f.write(result)
        rec=read(name)
        s=rec['games']
        assert len(s)==60
        for path,digest in rec['hashes'].items():assert sha(E/lane.name/path)==digest
        for engine,a in rec['metrics'].items():
            assert not a.get('fallbacks',0) and not a.get('flag',0)
        first=next(i for i,g in enumerate(s) if g['termination']=='wire_failure')
        assert all(g['termination'] in {'threefold_repetition','checkmate','insufficient_material','stalemate','fifty_moves'} for g in s[:first])
        assert all(g['termination']=='init_failure' and g['result']=='void' for g in s[first+1:])
        m=E/lane.name/'match.jsonl'
        stamp=datetime.datetime.fromtimestamp(m.stat().st_mtime,datetime.timezone.utc).isoformat()
        rows=[json.loads(l) for l in m.read_bytes().splitlines()]
        [wire]=[r for r in rows if r.get('failure')]
        assert wire['failure']=='wire_failure' and wire['before_ms']>wire['elapsed_ms'] and not wire['response']
        assert wire['pair']==s[first]['round']
        schedule[str(k)]=p['schedule'][str(k)][first:]
        failures[k]=dict(interrupted_round=wire['pair'],wire_arm=wire['engine'],in_flight_ms=wire['elapsed_ms'],remaining_ms=wire['before_ms'],
                         init_errors=dict(Counter(r['error'] for r in rows if r['event']=='init' and not r['accepted'])),
                         kept=first,replay=60-first,modified_utc=stamp)
        print(k,first,60-first,wire['engine'],flush=True)
    result=subprocess.check_output([sys.executable,'-B',str(F/'runner.py'),'summary',str(O)],cwd=F,env=env)
    s=json.loads(result)
    assert not s['usable_as_strength_screen'] and s['terminations']['wire_failure']==6 and s['terminations']['init_failure']==92
    assert sum(map(len,schedule.values()))==98
    if not (O/'SUMMARY.json').exists():
        with (O/'SUMMARY.json').open('xb') as f:f.write(result)
    assert read(O/'SUMMARY.json')==s
    for pth in E.rglob('*'):
        if pth.is_file():files[pth.relative_to(F).as_posix()]=sha(pth)
    note=dict(original_plan=ORIG,files=files,failures=failures,schedule=schedule,
              shutdown=sha(R/'shutdown.json'),summary=sha(O/'SUMMARY.json'),script=sha(Path(__file__)))
    save(O/'audit.json',note)
    print(s['trial_wdl'],s['terminations'])
if __name__=='__main__':verify_first()

