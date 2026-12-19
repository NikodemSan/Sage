"""Create local, input-only snapshots of two supplied builds and a predeclared opening list."""
import sys,shutil,hashlib,json,subprocess
from pathlib import Path
U=Path(__file__).resolve().parent
def directory(rel):
    t=(U.parent/rel).resolve()
    assert t.is_relative_to(U.parent) and t!=U.parent
    return t
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):
    with p.open('x',encoding='utf8',newline='\n') as f:json.dump(x,f,sort_keys=True,indent=1)
def create(dest,spec,plan,diagnostics=()):
    d=directory(dest)
    if d.exists():assert not any(d.iterdir())
    else:d.mkdir()
    assert d!=U
    assert len(plan)>250
    with (d/'MATCH.md').open('x',encoding='utf8',newline='\n') as f:f.write(plan)
    shutil.copyfile(U/'assemble.py',d/'assemble.py')
    pins={}
    for name,cfg in spec['arms'].items():
        src=directory(cfg['path'])
        pins[name]={f:sha(src/f) for f in ('agent.py','sl_spec.py','zboard.py','zengine.py','zeval.py','zsearch.py','weights.npz')}
        assert pins[name]['weights.npz']==cfg['network']
    panel=directory(spec['panel'])
    spec['opening_files']={n:sha(panel/n) for n in ('opening-audit.json','openings.py','select_starts.py')}
    save(d/'spec.json',spec)
    save(d/'pins.json',pins)
    (d/'assessment').mkdir()
    for name,rel in diagnostics:
        assert Path(name).name==name and not (d/'assessment'/name).exists()
        shutil.copyfile(directory(rel),d/'assessment'/name)
    subprocess.run([sys.executable,'-B','assemble.py'],cwd=d,check=True)

