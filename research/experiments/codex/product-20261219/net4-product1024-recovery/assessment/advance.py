"""Manually prepare a fresh transfer or real-clock test of a reviewed challenger. Never launch."""
import sys,json,re
from configure import create,directory,sha
from pathlib import Path
def read(p):return json.loads(p.read_bytes())
def source(path):
    m=read(path/'postmatch-sha256.json')
    for fn,h in m.items():assert sha(path/fn)==h,fn
    s=read(path/'evidence/SUMMARY.json')
    assert s['usable_as_strength_screen'] and s['games']==600
    assert read(path/'evidence/job-status.json')['status']=='verified'
    assert s['plan_sha256']==sha(path/'evidence/plan.json')
    assert all(not v['fallbacks'] and not v['init_failures'] for p in s['lanes'] for v in p['metrics'].values())
    assert all(key in ('checkmate','threefold_repetition','fifty_moves','insufficient_material','stalemate','ply_cap') for key in s['terminations'])
    cfg=read(path/'spec.json')
    assert cfg['clock']=='10+0.1' and cfg['pairs']==300
    return cfg,read(path/'pins.json'),s
def armhash(arm):
    p=directory(arm['path'])
    out={f:sha(p/f) for f in 'agent.py sl_spec.py weights.npz zboard.py zengine.py zeval.py zsearch.py'.split()}
    assert arm['network']==out['weights.npz']
    return out
def prepare(form,src,dest):
    assert form in ('transfer','confirmation') and all(re.fullmatch('net4-[a-z0-9-]+',p) for p in (src,dest))
    p=directory(src)
    cfg,pins,s=source(p)
    reference='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    assert cfg['arms']['control']['network']==reference and cfg['panel']!='net4-width512-validation/'+form
    assert all(pins[name]==armhash(d) for name,d in cfg['arms'].items())
    v=directory('net4-width512-validation')
    vm=read(v/'sha256.json')
    for k,h in vm.items():
        if k.startswith(form+'/') or k in ['PLAN.md','verified.json']:assert sha(v/k)==h
    tc,n=('10+0.1',300) if form=='transfer' else ('120+0.5',180)
    if form=='transfer':
        q='Does this identical trial generalize to previously unused uneven starts at the fast clock?'
        description='Repeat the identical two arms of the reviewed fast screen on new uneven positions. No changes to either engine.'
    else:
        q='Does the complete challenger beat the original conventional 512 package under competition time and balanced starts?'
        cfg['arms']['control']=dict(path='net4-width512-fast/k8',network=reference,shape=[6145,512],occupancy=False)
        k8=read(directory('net4-width512-fast/sha256.json'))
        for name,h in armhash(cfg['arms']['control']).items():assert h==k8['k8/'+name]
        description='Use the original conventional 512 with standard Sage EPYC search and no T13 speed patch as the control. Keep the full challenger identical to its earlier test. This deliberately measures the total package, so its components cannot be credited separately.'
    trial=armhash(cfg['arms']['trial'])
    baseline=armhash(cfg['arms']['control'])
    delta=sorted(k for k in trial if trial[k]!=baseline[k])
    assert delta and trial==pins['trial']
    plan=f"""# Independent {form} against conventional 512

Codex local desktop Ryzen experiment. Predeclared before using the openings. {q} {description} Source 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 with pinned input hashes in spec.json, pins.json and the earlier {src} archive digest. Trial SHA-256 {trial['weights.npz']}. Reference {reference}. Changed engine files {', '.join(delta)}. See assessment for that study and the separate panel construction. Opening families can overlap the discovery data.

Use all {n} paired starts and {2*n} games at {tc} under the official FEN-plus-clock API. Six processes pinned individually to physical cores, 128 MiB TT per player. One color reversal per opening, no early stop for results, no adjudication by score. Stop only on technical invalidation and retain all incomplete evidence. Count any loss on time, and report it as a reliability failure. No strength conclusion with unresolved technical failures or fallback. Check both durable runner output and independent legal replay and clocks. No tuning or re-selection on this panel.

Target at least 52 percent with paired 95 percent lower bound strictly above 50 percent. Report WDL, paired scores, bootstrap interval and descriptive Elo. Keep any prior match separate. A passing fast result would warrant competition-clock validation. Only balanced competition-clock results can support a candidate recommendation and neither panel establishes ratings against other opponents. The desktop is a hardware proxy. Do not promote or publish automatically."""
    spec=dict(question=q,event=cfg['event']+' '+form,clock=tc,panel='net4-width512-validation/'+form,pairs=n,changed=delta,arms=cfg['arms'])
    inputs=[('prior-'+Path(f).name,src+'/'+f) for f in ['REPORT.md','MATCH.md','postmatch-sha256.json','evidence/SUMMARY.json','evidence/plan.json','pins.json','spec.json']]
    inputs+=[('panel-'+f,'net4-width512-validation/'+f) for f in ['PLAN.md','sources.json','verified.json','sha256.json']]
    inputs.append(('advance.py','net4-width512-trials/advance.py'))
    create(dest,spec,plan,inputs)
if __name__=='__main__':prepare(*sys.argv[1:])
