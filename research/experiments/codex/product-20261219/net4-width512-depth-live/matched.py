"""Freeze T24's paired development test only if the integrated rule survives resource checks."""
import hashlib,json,sys,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
W=D.parent
H=W/'net4-width512-trials'
A=W/'net4-product1024-match'
V=W/'net4-width512-depth-rows'
OUT=W/'net4-width512-depth-match'
def j(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    assert __debug__ and not OUT.exists()
    assert sha(H/'configure.py')=='d654be20099320d2282259c9722c0dc5e877084a8db728e208bafb6f5844215f'
    assert sha(H/'assemble.py')=='da2b2bcf3859561a224f00d79b0f25ca66ebc7a046817a7f8d3fb9763c7bd8e9'
    sys.path.insert(0,str(H))
    from configure import create
    import build
    lock,verify,cost=j(D/'lock.json'),j(D/'verified.json'),j(D/'time.json')
    assert build.lock()==lock and lock['source'].startswith('5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38')
    for table in [lock['files'],verify['hashes'],cost['inputs']]:
        for key,h in table.items(): assert sha(D/key)==h,key
    for key,h in lock['results'].items():assert sha(V/key)==h
    assert all(cost['gate'].values()) and cost['passed']
    v=verify['summary']
    assert v['A']['roots']==48 and v['B']['roots']==72 and v['A']['different']+v['B']['different']>0
    r=cost['metrics']
    assert r['elapsed']['delta']<=.12 and r['nodes']['delta']<=.10 and r['nps']['delta']>=-.05
    assert sha(A/'postmatch-sha256.json')=='0e28b32e9b0eca7004a963019e887a6a04ce83dd208d61538e31b81cc02754ac'
    for fn in ('spec.json','pins.json','evidence/plan.json'):
        assert j(A/'postmatch-sha256.json')[fn]==sha(A/fn)
    spec=j(A/'spec.json')
    assert spec['panel']=='net4-width512-match' and spec['clock']=='10+0.1' and spec['pairs']==300
    ctrl=spec['arms']['control']
    assert ctrl['occupancy'] and j(A/'pins.json')['control']==lock['pinned']
    assert all(sha(W/ctrl['path']/f)==v for f,v in lock['pinned'].items())
    assert all(sha(W/spec['panel']/f)==v for f,v in spec['opening_files'].items())
    trial=dict(ctrl,path=D.name+'/trial')
    spec.update(arms=dict(control=ctrl,trial=trial),event='Sage 512 learned scout depth',
                question='Can the fitted depth adjustment improve playing strength in conventional 512?',
                changed=['zengine.py','zsearch.py'])
    plan=(D/'MATCH-PLAN.md').read_text(encoding='utf8')
    inputs=[(f.name,f.relative_to(W).as_posix()) for f in (
        Path(__file__),D/'PLAN.md',D/'lock.json',D/'verified.json',D/'time.json',D/'REPORT.md',
        V/'fit.json',V/'ANALYSIS.md',V/'held.json')]
    create(OUT.name,spec,plan,inputs)
    for args in [['referee.py'],['runner.py','freeze','engines','evidence']]:
        subprocess.run([sys.executable,'-B',*args],cwd=OUT,check=True)
    planned=j(OUT/'evidence/plan.json')
    ref=j(A/'evidence/plan.json')
    assert planned['files']['control']==ref['files']['control']
    assert planned['weights']['control']==planned['weights']['trial']==ctrl['network']
    assert all(planned[k]==ref[k] for k in ('schedule','timing','lanes','threads','dependencies','games_planned','import_limit_ms'))
    print('Frozen schedule only',sha(OUT/'evidence/plan.json'))
if __name__=='__main__':main()
