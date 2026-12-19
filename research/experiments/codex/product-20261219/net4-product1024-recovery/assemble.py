"""Build an isolated two-arm SageOps match from an existing paired runner. Never starts play."""
import json,hashlib,os,sys,re,shutil,ast
from pathlib import Path
R=Path(__file__).resolve().parent
H=R.parent/'net4-width512-fast-match'
J=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,s):
    ast.parse(s)
    with (R/name).open('x',encoding='utf8',newline='\n') as f:f.write(s)
def sub(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def between(s,a,b,t):
    assert s.count(a)==1 and s.count(b)==1
    i=s.index(a)
    j=s.index(b,i)
    return s[:i]+t+s[j:]
def sibling(name):
    p=(R.parent/name).resolve()
    assert p.is_relative_to(R.parent) and p!=R.parent
    return p
def build():
    spec=J(R/'spec.json')
    assert not (R/'engines').exists() and not (R/'evidence').exists()
    assert spec['question'] and (R/'MATCH.md').stat().st_size>250
    assert sha(H/'evidence/plan.json')=='d5ab52535bb210e8e14eb140f80f9359cfedb4f540f8366fe59b0fab108aceff'
    plan=J(H/'evidence/plan.json')
    for f,h in plan['harness'].items():assert sha(H/f)==h
    payload=['agent.py','sl_spec.py','zboard.py','zengine.py','zeval.py','zsearch.py','weights.npz']
    pins=J(R/'pins.json')
    assert set(pins)==set(spec['arms'])=={'control','trial'}
    networks={}
    for arm,d in spec['arms'].items():
        p=sibling(d['path'])
        assert set(pins[arm])==set(payload)
        assert {f:sha(p/f) for f in payload}==pins[arm]
        assert d['occupancy'] in (True,False)
        assert d['network']==pins[arm]['weights.npz']
        networks[arm]=d['network']
    changed=sorted(f for f in payload if pins['control'][f]!=pins['trial'][f])
    assert changed==spec['changed'] and changed
    panel=sibling(spec['panel'])
    for n in ['opening-audit.json','openings.py','select_starts.py']:
        assert sha(panel/n)==spec['opening_files'][n],n
        shutil.copyfile(panel/n,R/n)
    candidate_tag=spec['event']
    assert re.fullmatch(r'[a-zA-Z0-9 +._-]+',candidate_tag)
    n=spec['pairs']
    assert n>=12 and n%12==0
    tc=spec['clock']
    init,inc={'10+0.1':(10000,100),'120+0.5':(120000,500)}[tc]
    assert sum(x['selected'] for x in J(R/'opening-audit.json')['audit'])==n
    shutil.copyfile(H/'launch_check.py',R/'launch_check.py')
    s=(H/'runner.py').read_text(encoding='utf8')
    s=sub(s,'"""Frozen paired-color 512 search speed trial."""','"""Frozen paired-colour test with independently pinned arms."""')
    s=between(s,'MODELS = ','ARMS = ','''SPEC = json.loads((ROOT/"spec.json").read_bytes())
PINS = json.loads((ROOT/"pins.json").read_bytes())
''')
    s=sub(s,'TC = {"initial_ms": 10000, "increment_ms": 100, "max_ply": 600}',
          'TC = '+repr(dict(initial_ms=init,increment_ms=inc,max_ply=600)))
    s=sub(s,'CHANGED = ("zboard.py","zsearch.py")','CHANGED = '+repr(tuple(changed)))
    s=sub(s,'"MATCH.md", "prepare.py", "recount.py"','"MATCH.md", "assemble.py", "spec.json", "pins.json", "recount.py"')
    s=sub(s,'    paths = build_paths(scratch)\n    original =','    assert not scratch.exists() and not out.exists()\n    paths = build_paths(scratch)\n    original =')
    s=between(s,'    for arm,path in paths.items():','    fingerprints =', '''    for arm,path in paths.items():
        folder=(ROOT.parent/SPEC["arms"][arm]["path"]).resolve()
        assert folder.is_relative_to(ROOT.parent)
        for f,h in PINS[arm].items():
            assert f in sources and sha(folder/f)==h
            shutil.copyfile(folder/f,path/f)
            assert sha(path/f)==h
        assert sum((path/f).stat().st_size for f in sources) < 50_000_000
''')
    s=between(s,"    report=read_json(ROOT/'assessment/verified.json')","    schedules =",'''    audit=read_json(ROOT/'opening-audit.json')
    panel={x['fen'] for x in audit['audit'] if x['selected']}
    assert len(panel)==len(LINES)
''')
    s=sub(s,'        assert board.is_valid()','        assert board.is_valid() and board.fen() in panel')
    s=sub(s,'for name,line in LINES))==300','for name,line in LINES))=='+str(n))
    s=sub(s,'for row in schedule})==100','for row in schedule})=='+str(n//3))
    s=sub(s,'{"control":25,"fast512":25}',repr({'control':n//12,'fast512':n//12}))
    s=between(s,'        "question":','        "weights": referee.NETWORKS', '''        "question": SPEC["question"],
        "source":{"sage_epyc":referee.BASE,"arms":SPEC["arms"],"pins":PINS},
        "diagnostics":{f.name:sha(f) for f in (ROOT/"assessment").glob("*") if f.is_file()},
''')
    s=sub(s,'Fixed 600 games','Fixed '+str(2*n)+' games')
    if inc==500:s=sub(s,'Identical budget adapter supplies 100 ms increment.','Standard API uses 500 ms increment.')
    s=sub(s,'    assert all(manifest(paths[name], entries) == entries for name, entries in plan["files"].items())','''    assert all(manifest(paths[name], entries) == entries for name, entries in plan["files"].items())
    assert plan["source"]["pins"]==PINS and plan["timing"]==TC
    for name,path in paths.items():
        assert not (path/"params.json").exists()
        assert {f.name for f in path.glob("*.py")} == {x for x in PINS[name] if x.endswith(".py")}''')
    write('runner.py',s.replace('fast512','trial'))
    s=(H/'referee.py').read_text(encoding='utf8')
    s=between(s,'NETWORKS = ','def digest(path):','NETWORKS = '+repr(networks)+'\n')
    b='''    import zengine,sl_spec
    for module in (zengine,sl_spec):
        assert Path(module.__file__).resolve().parent==directory.resolve()
    here=Path(__file__).resolve().parent
    config=json.loads((here/'spec.json').read_bytes())['arms'][tag]
    assert hasattr(zboard,'ST_OCCUPANCY')==config['occupancy']
    assert hasattr(zboard,'ST_PAWN_KEY')==config['occupancy']
    assert tuple(agent.ENGINE.w1.shape)==tuple(config['shape'])
    assert agent.ENGINE.tt.nbytes==128*1024*1024
    assert zeval.KING_REGION.tolist()==[2*(i//16)+i%8//4 for i in range(64)]
    if 'params' in config:
        assert all(zsearch.PARAMS[k]==val and getattr(zsearch,k)==val for k,val in config['params'].items())
    for fn,h in json.loads((here/'pins.json').read_bytes())[tag].items():
        if fn.endswith('.py'): assert digest(directory/fn)==h
    assert increment == '''+str(inc)+'\n'
    s=between(s,"    assert hasattr(zboard,'ST_OCCUPANCY')",'    import zengine\n    budget =',b)
    if inc==500:
        s=between(s,'    import zengine\n    budget =','    print(json.dumps({"ready"', '')
        s=sub(s,'default=100)','default=500)')
        s=sub(s,'Fast-clock FEN','Competition-clock FEN')
    s=sub(s,'Event="Sage 512 speed package vs standard 512", TimeControl="10+0.1"',
              'Event='+repr(candidate_tag)+', TimeControl='+repr(tc))
    write('referee.py',s.replace('fast512','trial'))
    s=(H/'recount.py').read_text(encoding='utf8')
    s=sub(s,"==['zboard.py','zsearch.py']",'=='+repr(changed))
    s=sub(s,"[str(cpu)])==100","[str(cpu)])=="+str(n//3))
    s=sub(s,"=='10+0.1'",'=='+repr(tc))
    s=sub(s,"{'white':10000.,'black':10000.}",repr(dict(white=float(init),black=float(init))))
    s=sub(s,'clocks[c]+=100-t','clocks[c]+='+str(inc)+'-t')
    s=sub(s,'range(1,601)','range(1,'+str(2*n+1)+')')
    s=sub(s,'==len(audit)==300','==len(audit)=='+str(n))
    s=sub(s,"'all 600 games verified, 300 pairs'",repr(f'all {2*n} games verified, {n} pairs'))
    s=sub(s,"'fifty_moves':b.is_fifty_moves()", "'fifty_moves':b.is_fifty_moves(),'stalemate':b.is_stalemate(),'local_ply_cap':b.ply()>=600")
    s=sub(s,"print(dict(metrics))",'''print(dict(metrics))
print("Arm name map",read(Path("spec.json"))["arms"])
import numpy as np
rng=np.random.default_rng(18122026)
penta=np.bincount([round(x*4) for x in q],minlength=5)
pct=rng.multinomial(len(q),penta/len(q),size=50000)@np.arange(5)*25/len(q)
ci=np.percentile(pct,[2.5,97.5])
print("Independent 50k pairs bootstrap percent",ci.tolist())
assert max(abs(ci-100*np.array(s["paired_95_score"])))<1.0''')
    write('recount.py',s.replace('fast512','trial'))
    print('Assembled',tc,n,changed)
if __name__=='__main__':build()

