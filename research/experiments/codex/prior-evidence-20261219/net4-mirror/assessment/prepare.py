from pathlib import Path
import json,hashlib,shutil
H=Path(__file__).resolve().parent
R=H.parent
old=R.parent/'net4-data-rebuild'
read=lambda p: json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
plan=read(old/'assessment/plan.json')
spec=read(R/'fast/run/status.json')
assert spec['state']=='complete' and spec['engine_check']['exact']==837
base=read(old/'fast/run/status.json')
assert spec['history'][-1]<=1.1*base['history'][-1]
assert spec['engine_check']['mae']<=1.1*base['engine_check']['mae']
original=plan['files']
plan['files']={}
for arm,network in [('pin',old/'fast/run/epoch-4.npz'),('new',R/'export/weights.npz')]:
    d=H/arm
    d.mkdir()
    for n,h in original.items():
        source=old/'assessment/engine'/n
        assert sha(source)==h
        shutil.copyfile(network if n=='weights.npz' else source,d/n)
    plan['files'][arm]={n:sha(d/n) for n in original}
    assert sha(d/'weights.npz')==(base if arm=='pin' else spec)['engine_check']['sha256']
plan.update(candidate='mirror export epoch 4',control='data-rebuild epoch 4',assignment='new=mirrored, pin=unmirrored. Separate processes per net and CPU, alternate order within lane.')
(H/'plan.json').write_text(json.dumps(plan,indent=2))
