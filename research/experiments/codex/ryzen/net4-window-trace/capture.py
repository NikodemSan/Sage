"""Recreate accepted aspiration call state. Large array snapshots stay local."""
from pathlib import Path
import sys
W=Path(__file__).resolve().parent
P=W.parent/'net4-root-ranking'
sys.path.insert(0,str(P))
from child import *
lanes=[['t10-0-18','t10-0-19','t61-4-15','t61-4-19'],['g5'],['g1'],['g7'],['g0'],['g8']]
def worker(i,keys):
    import numpy as np
    plan=read(W/'capture.json')
    assert all(sha(P/f)==d for f,d in plan['inputs'].items())
    assert sha(Path(__file__))==plan['script']
    cases=read(P/'cases.json')
    e=child_engine(cases[keys[0]]['case'].get('arm','pin'),i)
    import zsearch as zs
    for key in keys:
        c=cases[key];v=read(P/f'raw/{key}.json')
        if key.startswith('g'):prior,run=prime.run_case(int(key[1:]),c['case'],c['game'],read(P/'plan.json'))
        else:prior,run=timed(c,e)
        assert prior==v['prime']
        rec=Recorder(v['original']['depth']);zs.negamax=rec
        try:replay=run()
        finally:zs.negamax=rec.orig
        if key.startswith('g'):assert replay[-1]
        assert rec.calls==v['trace']
        state=rec.saved
        path=W/f'state/{key}.npz'
        with path.open('xb') as f:np.savez(f,**{str(j):a for j,a in enumerate(state)})
        write(W/f'raw/capture-{key}.json',dict(plan=sha(W/'capture.json'),key=key,prior=len(prior),control=v['original'],state=sha(path),trace=hashlib.sha256(json.dumps(rec.calls,sort_keys=True).encode()).hexdigest()))
        print(key,len(prior),v['original'],flush=True)
        del rec,run,state
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]),sys.argv[2:])
    else:
        paths=['probe.py','child.py','child_build.py','child-build.json','archive.py','build.py','prime.py','cases.json','plan.json']
        for key in sum(lanes,[]):
            paths.extend([f'raw/{key}.json',f'raw/{"detail" if key.startswith("t10") else "child"}-{key}.json'])
        write(W/'capture.json',dict(lanes=lanes,script=sha(Path(__file__)),inputs={f:sha(P/f) for f in paths},
            design='Restore the last accepted aspiration state and verify the full trace for g5, four other significant reply disagreements, C00 at D15 and D19, and E91 at D18 and D19. Test lower and upper edge separately at full depth, then trace the cutoff. Compare on original reference side. Diagnostics only.'))
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda v:subprocess.run([sys.executable,'-B',__file__,str(v[0]),*v[1]],check=True),enumerate(lanes)))
