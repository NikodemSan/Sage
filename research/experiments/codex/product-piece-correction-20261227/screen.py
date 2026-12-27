"""Create a new screen from the published fast match. No games are launched."""
import hashlib, json, sys, shutil
from pathlib import Path

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_bytes())

here = Path(__file__).resolve().parent
old, new = map(Path,sys.argv[1:3])
kind, pin = sys.argv[3:]
assert kind in ('product','dense') and len(pin)==40
spec = read(here/(kind+'.json'))
checks = read(here/('check-'+kind+'.json'))
assert checks['spec']==sha(here/(kind+'.json')) and checks['passed']
assert spec['source']==kind
changed = sorted(f for f,h in spec['trial'].items() if spec['control'].get(f)!=h)
assert changed == ['zboard.py','zengine.py','zsearch.py']
count = len(spec['control'])
base = 'net4-product-dense-choices/stage/12' if kind=='dense' else 'sage-main-product'
assert count == (79 if kind=='dense' else 77)
assert len(spec['trial'])==count
assert kind in ('product','dense') and spec['control']['weights.npz']==spec['trial']['weights.npz']
assert not new.exists()
new.mkdir()
def load(n):return (old/n).read_bytes().decode()
def put(n,s):
    if n.endswith('.py'): compile(s,n,'exec')
    with (new/n).open('xb') as f:f.write(s.encode())
def change(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def sub(s,a,b,c):
    i=s.index(a)
    return s[:i]+c+s[s.index(b,i):]
for n in ('launch_check.py','session.py','combine.py','opening-audit.json','openings.py','export_match.py','readout.py','.gitattributes'):
    shutil.copyfile(old/n,new/n)
s=load('check_pgn.py').replace("label in ('both','match')","label in ('first','both','match')")
s=s.replace("    scores={}","    if label=='first': n,clock,logs=300,'10+0.1',[R/'first']\n    scores={}")
put('check_pgn.py',s)
s=load('prepare.py')
s=sub(s,'FIT=D/',"OPENINGS=",f"""FIT=D/'net4-product-piece-correction'
MAIN=D/{base!r}
KIND={kind!r}
PROVENANCE='{checks['spec']}'
CONTROL='{spec['control']['weights.npz']}'
PIN='{pin}'
""")
s=sub(s,'PROTOCOL=','SEED=',f"""PROTOCOL='{sha(here/('check-'+kind+'.json'))}'
TRIAL=CONTROL
""")
s=sub(s,'CHANGED=',"    assert not set(c)-set(t)",f"""CHANGED={changed!r}


def check_pins(c,t):
    assert len(c)==len(t)=={count}
""")
s=sub(s,'    assert sha(MAIN/',"    pins={'control'",'''    assert sha(FIT/(KIND+'.json'))==PROVENANCE and sha(FIT/('check-'+KIND+'.json'))==PROTOCOL
    models=read(FIT/(KIND+'.json'))
    check=read(FIT/('check-'+KIND+'.json'))
    assert check['passed'] and check['spec']==PROVENANCE and models['source']==KIND
    c,t=models['control'],models['trial']
    check_pins(c,t)
    assert all(sha(MAIN/n)==h and sha(FIT/KIND/n)==t[n] for n,h in c.items())
    checks={KIND+'.json':PROVENANCE,'check-'+KIND+'.json':PROTOCOL,**models['scripts']}
    assert all(sha(FIT/n)==h for n,h in checks.items())
''')
s=sub(s,'Does the fourth',"?',","Do independent non-pawn residual corrections improve playing strength at equal clock")
put('prepare.py',s)
s=sub(load('runner.py'),'CHANGED = ','HALF =',f'CHANGED = {tuple(changed)!r}\n')
s=change(s,'sorted(sources+["zdense.py","zpaired.py"]) and len(sources)==77','sources and len(sources)=='+str(count))
s=change(s,'DATA/"net4-product-dense-choices"/"stage"/"12"/f',f'DATA/"net4-product-piece-correction"/{kind!r}/f')
s=change(s,'DATA/"net4-product-dense-choices"/n','DATA/"net4-product-piece-correction"/n')
s=change(s,'DATA/"sage-main-product"/f',f'DATA/{base!r}/f')
put('runner.py',s)
put('recount.py',change(load('recount.py'),'net4-product-dense-choices','net4-product-piece-correction'))
s=change(load('referee.py'),'f2d6dcae460be3047e4a1b96d6ddf2e575b484b0',pin)
s=change(s,"    if tag=='trial':",f"""    assert agent.ENGINE.corr.shape==(2,49152 if tag=='trial' else 16384)
    if config['network']=='63ade73e27df9f834624c9fdfc5683bb655efaff8f1e210ab07524cdf7042a85':""")
put('referee.py',change(s,'Sage dense vs original Product 1024 T13','Sage non-pawn correction vs pawn only'))
s=load('MATCH.md')
s=sub(s,'# Dense Product','## Spending decision',f"""# Does separate non-pawn correction improve play?

Codex, Windows Ryzen 5 5600XT. [Design and implementation](../product-piece-correction-20261227/PLAN.md) before grading. The two players differ only in {', '.join(changed)}. The [control revision](https://github.com/NikodemSan/Sage/tree/{pin}) is the playing release at preparation, using {kind}. The file lists are in pins.json under each half. The network SHA-256 is {spec['control']['weights.npz']} in both players. Both plans frozen before any games.

""")
s=change(s,'the [fresh 120+0.5 reserve](../product-third-reserve-20261227/PLAN.md)','a new independent 120+0.5 test')
s=change(s,'Cold import checked separately with 3.12 and 3.14.', 'Cold import checked separately with 3.12.')
s=sub(s,'Use sibling','In each eligible half','''Use sibling net4-product-piece-correction with published checks and manifests, restoring the selected builds as in PLAN.md. In a clean net4-product-piece-games with root scripts, MATCH.md and opening-audit.json run python -B prepare.py order then freeze and verify in place of order. ''')
put('MATCH.md',s)
