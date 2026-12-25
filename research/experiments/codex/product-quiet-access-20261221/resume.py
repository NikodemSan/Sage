"""Keep roots with no sampled alternatives as zero-count observations.

The original search and its manifest stay frozen. Use 'complete' in place
of collect.py all, then 'score' in place of opportunity.py.
"""
import json
import subprocess
import sys
import time
import collect
from build import CPU, STRIDE, R, read, save, sha

original_inspect = collect.inspect


def with_empty(x, legal):
    if len(x):
        return original_inspect(x, legal)
    import numpy as np
    assert x.shape == (0, STRIDE) and x.dtype == np.int64
    return dict(nonempty=0, actions=0, aligned=0, at_cap=0, complete=0, fork_nodes=0)


def score():
    import opportunity as op
    import numpy as np
    original = op.groups

    def groups(x):
        if len(x):
            return original(x)
        with_empty(x, False)
        template = original(np.zeros((1,STRIDE), dtype=np.int64))
        return {part:dict.fromkeys(fields,0) for part,fields in template.items()}

    op.groups = groups
    op.main()


def main():
    assert __debug__ and sha(R/'inputs.json') == '233577c61a3fa9448cb4fd8a88544da3a92539c5f0a447d099f06af94eb1b48e'
    assert sha(R/'opportunity.py') == 'dd94173b899c0d28e34905e18de027bef5cbf454b71e24bf469d1b4a425b328a'
    assert sha(R/'collect.py') == 'f083a9730581cb0e6ff3eb341e8d74eddc5c7f0fd497246d1bf155dbfccacc58'
    if sys.argv[1:] == ['score']:
        score()
        return
    collect.pins()
    assert read(R/'check.json')['manifest'] == sha(R/'inputs.json')
    collect.inspect = with_empty
    if len(sys.argv) == 3 and sys.argv[1]=='worker':
        collect.worker(int(sys.argv[2]), 'all')
        return
    assert sys.argv[1:] == ['complete'] and not (R/'all.json').exists()
    plan = read(R/'roots.json')
    saved = {}
    todo = {}
    for t in plan:
        stem = collect.path(t)
        if stem.with_suffix('.json').is_file():
            meta = read(stem.with_suffix('.json'))
            assert meta['manifest'] == sha(R/'inputs.json')
            assert sha(stem.with_suffix('.npz')) == meta['sha']
            saved[str(t['slot'])] = meta['sha']
        else:
            assert not stem.with_suffix('.npz').exists()
            todo.setdefault(CPU[t['slot'] % len(CPU)], []).append(t['slot'])
    print('preserved',len(saved),'remaining per lane',{k:len(v) for k,v in todo.items()})
    start = time.monotonic()
    with (R/'resume.log').open('a',encoding='utf8') as log:
        procs = [subprocess.Popen([sys.executable,'-B','-u',__file__,'worker',str(cpu)],
            creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log) for cpu in todo]
        codes = [p.wait() for p in procs]
    print('exit',codes,'elapsed',round(time.monotonic()-start,3),flush=True)
    assert not any(codes), 'read resume.log'
    collect.pins()
    result = collect.verify('all')
    assert all(saved[str(k)]==result['logs'][k]['sha'] for k in map(int,saved))
    empty = [r['slot'] for r in result['logs'] if r['actions']==0]
    assert all(result['logs'][k]['fork_nodes']==0 for k in empty)
    print('empty',empty)
    result.update(resume_seconds=time.monotonic()-start, resume_source=sha(R/'resume.py'),
                  already_complete=sorted(map(int,saved)), pending=todo, empty=empty)
    save(R/'all.json',result)


if __name__ == '__main__':
    main()
