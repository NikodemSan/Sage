"""Adapt the existing independent two-second screening workflow, without changing it."""
from pathlib import Path
import hashlib,json,shutil
R=Path(__file__).resolve().parent
P=R.parents[1]/'net4-width512-joint/Stage1'
assert not (R/'engine').exists() and not (R/'evidence').exists()
original=json.loads((P/'evidence/plan.json').read_bytes())
def get(f):
    assert hashlib.sha256((P/f).read_bytes()).hexdigest()==original['files'][f]
    return (P/f).read_text()
def out(f,s):
    (R/f).write_text(s,encoding='utf8',newline='\n')
for f in ['Start.cmd','Status.cmd']:
    get(f)
    shutil.copyfile(P/f,R/f)
out('control.py',get('control.py').replace('three networks','two networks'))
s=get('setup_stage.py').replace("ARMS='ABC'","ARMS='BC'")
s=s[:s.index('WEIGHTS=')]+"""WEIGHTS={'B':'04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'}
MODELS={'B':'conventional 512','C':'phase 14 split 512'}
"""+s[s.index('def sha('):]
s=s.replace('def prepare():',"""if (OUT/'plan.json').exists(): WEIGHTS['C']=read(OUT/'plan.json')['weights']['C']
def prepare():""").replace('0c035f88ce4219756caf03ea6123b04b6c207d7af2c09c851050db9249c8c86d','46c13b6d8e606536db03d200041dd4e97c9eff334e27d4f61636ba39acda6fa0').replace('2574c69a80365885202b0014fae34f6c0059d48cec56d8743146e5b9b0ca59ba','51254dc2dbe9269616c6300ec576e4c0f423c29a31267cf63252a334065d4a42')
s=s[:s.index("    assert report['steps']")]+"""    assert report['steps']==198144
    WEIGHTS['C']=report['exports']['epoch-4.npz']
    assert report['lock']=='3624fb9d8077220c8122aa792c91f3c032459bcfc942092e57dca01ae721194f-epochs-4'
    assert all(v['exact']==837 for v in report['scores'].values())
    assert read(training/'deltas.json')['weights']==WEIGHTS['C']==read(ROOT.parent/'pipeline.json')['weights']
    assert read(training/'deltas.json')['compared']['switch']==92
    for f,h in files.items():assert sha(ROOT.parent/f)==h
    for f,h in read(ROOT.parent/'fast/ready.json')['files'].items():assert sha(ROOT.parent/'fast'/f)==h
    assert sha(training/'training.log')==report['log']
    assert sha(training/'resume.pt')==report['optimizer']
    for f,h in report['exports'].items():assert sha(training/f)==h
    paths={'B':BASE/'net4-width512/fast/run-4/epoch-4.npz','C':training/'epoch-4.npz'}
    sources={}
    import subprocess
    for p in (BASE/'net4-width512-phase-cost/k8').glob('*.py'):
        assert p.read_bytes()==subprocess.check_output(['git','-C',str(BASE/'sage-public-research'),'show','5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38:sage_epyc/'+p.name])
        sources[p.name]=p if p.name!='zeval.py' else ROOT.parent/p.name
"""+s[s.index('    assert set(sources)'):]
s=s.replace("practical='C-A',adapter='joint-3-16'","adapter='phase14'").replace('games=120,positions=720,seed=16122602','games=720,positions=720,seed=17122614').replace("'selftest.py']","'selftest.py','prepare.py']")
out('setup_stage.py',s)
s=get('runner.py').replace('len(b.piece_map())>=9','len(b.piece_map())>=7').replace("models['A'].game_hashes==",'').replace('Loading three models','Loading two models')
s=s[:s.index('        assert e.mode')]+"""        assert e.mode==1 and e.w1.shape==((12289 if a=='C' else 6145),512)
        assert e.w2.size==8200
"""+s[s.index('        assert e.tt.nbytes'):]
out('runner.py',s)
s=get('report.py').replace("len({r['eco'] for r in rows})","len({r['id'] for r in rows})").replace('for _ in range(6)','for _ in range(1)').replace('reshape(-1,6)','reshape(-1,1)').replace("('CB','CA','BA')","('CB',)").replace('C-A compares with epoch four.','')
s=s.replace("('9-20',[x['pieces']<=20 for x in rows]),('21-32',[x['pieces']>=21 for x in rows])","(str(lo)+'-'+str(hi),[lo<=x['pieces']<=hi for x in rows]) for lo,hi in ((7,11),(12,15),(16,21),(22,32),(7,13),(14,32))")
s=s.replace("halves=[float(change.reshape(-1,1)[k::2].mean())","halves=[float(change.reshape(-1,6)[k::2].mean())")
s=s.replace('import numpy as np','import numpy as np')
out('report.py',s)
s=get('selftest.py')
s=s[:s.index('            w=256')]+"""            w=512
            assert z['w1'].shape==((12289 if a=='C' else 6145),512) and z['w2'].size==8200
            if a=='C':
                assert json.loads(str(z['metadata']))['contract']['phase_split']==14
                assert not np.array_equal(z['w1'][:6144],z['w1'][6144:-1])
"""+s[s.index("            assert z['b1']"):]
s=s.replace("assert sum(p['ply']%2 for p in case['picks'])==3","assert len(case['picks'])==1").replace('i%2',"(case['id']//6)%2")
s=s.replace('len(orders)==6 and set(orders.values())=={20}','len(orders)==2 and set(orders.values())=={60}').replace('==2161','==1441')
s='\n'.join(t for t in s.splitlines() if "['C-A']" not in t and "['B-A']" not in t)
out('selftest.py',s+'\n')
print('Prepared two-arm screening harness')

