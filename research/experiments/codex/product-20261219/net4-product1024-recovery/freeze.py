"""Freeze the technical-game supplement using only the verifier and original inputs."""
from original import R,F,E,O,read,sha,save,ORIG
from collections import Counter
from pathlib import Path
import shutil
T=R/'evidence'
S=R/'engines'
def derive():
    audit=read(O/'audit.json')
    assert audit['original_plan']==ORIG==sha(E/'plan.json')==sha(O/'plan.json')
    assert audit['summary']==sha(O/'SUMMARY.json') and audit['shutdown']==sha(R/'shutdown.json')
    assert audit['script']==sha(R/'original.py')
    assert not read(O/'SUMMARY.json')['usable_as_strength_screen']
    old=read(O/'plan.json')
    kept=0
    checks=['RECOVERY.md','freeze.py','resume.py','original.py','shutdown.json','original/audit.json','original/SUMMARY.json']
    groups=Counter()
    for k in old['lanes']:
        name=f'original/cpu{k}/verification.json'
        checks.append(name)
        lane=read(R/name)
        assert lane['cpu']==k
        ordered=old['schedule'][str(k)]
        assert len(lane['games'])==len(ordered)
        redo=[]
        for a,g in zip(ordered,lane['games'],strict=True):
            assert all(g[f]==v for f,v in a.items())
            if g['termination'] in ('wire_failure','init_failure'):
                redo.append(a)
                groups[a['opening']]+=1
            else:
                kept+=1
                assert not redo and g['score'] in (0,.5,1)
        assert redo==audit['schedule'][str(k)]
    assert kept==262 and Counter(groups.values())=={2:48,1:2}
    return dict(old,question='Technical supplement only, after the invalid T23. See RECOVERY.md.',
                stop='Play all 98 original technical slots. No selection by outcome.',
                report='All outcomes and technical incidents. No decision on this fragment or promotion.',
                schedule=audit['schedule'],games_planned=98,openings_count=len(groups),
                recovery=dict(original_plan=ORIG,kept=kept,files={n:sha(R/n) for n in checks}))
def place(prefix,files):
    for name,h in files.items():
        x=F/prefix/name
        y=R/prefix/name
        assert x.resolve().is_relative_to(F) and y.resolve().is_relative_to(R)
        assert sha(x)==h
        y.parent.mkdir(exist_ok=True,parents=True)
        if not y.exists():shutil.copyfile(x,y)
        assert sha(y)==h
def main():
    assert not (T/'plan.json').exists() and not (T/'job-status.json').exists()
    p=derive()
    for n,h in read(O/'audit.json')['files'].items():assert sha(F/n)==h
    place('',p['harness'])
    place('assessment',p['diagnostics'])
    for arm,files in p['files'].items():
        place('engines/'+arm,files)
    T.mkdir(exist_ok=True)
    import runner
    save(T/'plan.json',p)
    assert runner.validate(S,T)[0]==p
    print(sha(T/'plan.json'),{k:len(s) for k,s in p['schedule'].items()})
if __name__=='__main__':main()
