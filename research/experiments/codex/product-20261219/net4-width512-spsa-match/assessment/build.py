"""Codex. Match one data-driven search package as published, with no adaptation."""
import sys,os,ast,subprocess,shutil,json
from pathlib import Path
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R.parent/'net4-width512-trials'))
from configure import create,sha,save
pin='1278476f7200534e466b12e2b5f71bf50a602674'
repo=R.parent/'sage-public-research'
rel='research/experiments/claude/raw/spsa/spsa_epyc_v4_params.json'
raw=subprocess.check_output(['git','show',pin+':'+rel],cwd=repo)
assert raw.replace(b'\r\n',b'\n')==(repo/rel).read_bytes().replace(b'\r\n',b'\n')
d=json.loads(raw)
assert len(d)==19 and not os.getenv('SAGE_PARAMS')
s=R.parent/'net4-width512-fast'/'k8'
pins=json.loads((s.parent/'sha256.json').read_bytes())
files=['zsearch.py','agent.py','sl_spec.py','weights.npz','zboard.py','zengine.py','zeval.py']
for f in files: assert sha(s/f)==pins['k8/'+f]
assert not (s/'params.json').exists()
x=(s/'zsearch.py').read_bytes()
assert b'\r' not in x
k=next(n.value for n in ast.parse(x).body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='PARAMS')
old={p.arg:ast.literal_eval(p.value) for p in k.keywords}
assert all(type(v)==type(old[f]) for f,v in d.items())
delta={f:[old[f],v] for f,v in d.items() if old[f]!=v}
print('changed values',delta)
t=b'\n_load_params()\nglobals().update(PARAMS)'
assert x.count(t)==1
new=x.replace(t,b'\nPARAMS.update('+repr(d).encode('ascii')+b')'+t)
dpath=R/'engine'
dpath.mkdir()
for f in files:
    if f=='zsearch.py':(dpath/f).write_bytes(new)
    else:shutil.copyfile(s/f,dpath/f)
save(R/'changes.json',dict(commit=pin,source=rel,all_values=d,changes=delta))
ctrl=dict(path='net4-width512-fast/k8',network='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982',shape=[6145,512],occupancy=False,params=old)
spec=dict(question='Do the 19 recorded SPSA settings transfer as a package to conventional 512 on the Ryzen?',event='Sage 512 SPSA vs default',clock='10+0.1',panel='net4-width512-match',pairs=300,changed=['zsearch.py'],arms={'control':ctrl,'trial':dict(ctrl,path='net4-width512-spsa/engine',params={**old,**d})})
plan="""# Test 16 | Direct SPSA transfer to conventional 512

Codex, 18 Dec 2026 UTC. Original 512 (same Net SHA256 04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982) on 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 versus the full 19 values of Claude's earlier SPSA run recorded at 1278476f7200534e466b12e2b5f71bf50a602674. Includes unchanged values. No speed changes, no further tuning. Old direct result on Net 4 was +23 +/-19, external results unclear and raw games missing. Reproduce with python -B build.py in net4-width512-spsa then use the independent launch procedure. Full defaults and overrides checked in preflight. Exact package differences in assessment/changes.json.

Fixed 600 games, 300 paired uneven TWIC 1600 starts on the same development panel as Test 14, 10+0.1 per side. Six independent physical cores on desktop Ryzen. No early stop except a technical problem. No other compute-intensive jobs. Require verification, second legal recount and no time or fallback failure. Use opening-pair bootstrap interval on the score and convert to descriptive Elo. Require at least 52% with lower 95% bound strictly above 50% to prioritise extension to an independent panel. A failure does not rule out smaller effects or a different result at a slower time control. No tuning by opening, merging or promotion. If inconclusive, carry conclusions to review and prioritise higher-upside work."""
create('net4-width512-spsa-match',spec,plan,[('spsa.json','sage-public-research/'+rel),('build.py',R.name+'/build.py'),('changes.json',R.name+'/changes.json')])
