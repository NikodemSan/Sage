"""Create the policy comparison from two checked cold packages and the last harness."""
from pathlib import Path
import hashlib,json,sys,re
R=Path(__file__).resolve().parent
D=R.parent
F=D/'net4-product-policy-cost'
O=D/'net4-product-runtime-games'
P=D/'net4-product-policy-reserve'
SEED=29122672
BASE='023cdee3e20a1d7af3aa1855372ea0f28f8f5337'
W='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
ADDED=['geometry.py','policy.npz','policy_core.py','zpolicy.py']
CHANGED=ADDED+['zsearch.py']
RULE='Require all 360 games, at least 183 points and inclusive one-sided opening-pair randomization p <= 0.025.'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def save(n,b):
    if isinstance(b,str):b=b.encode()
    if n.endswith('.py'):compile(b,n,'exec')
    if (R/n).exists():assert (R/n).read_bytes()==b,n
    else:
        with (R/n).open('xb') as w:w.write(b)

def change(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)

def region(s,a,b,repl):
    i=s.index(a)
    return s[:i]+repl+s[s.index(b,i):]

def make(pin):
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    assert re.fullmatch('[0-9a-f]{40}',pin)
    assert sha(O/'match/evidence/plan.json')=='6e05272f2251d533d0246d9399ac90d82f6dd6afa90de02a416c81c59f6490fb'
    old=read(O/'match/evidence/plan.json')
    for k,h in old['harness'].items():
        assert sha((O if (O/k).is_file() else O/'match')/k)==h
    for n in ('.gitattributes','launch_check.py','session.py','export_match.py',
              'readout.py','check_pgn.py','combine.py'):
        save(n,(O/n).read_bytes())
    src=lambda n:(O/n).read_bytes().decode('utf-8-sig')
    assert sha(P/'previous.json')=='900e52ec1d945ad4bec626b20d520c620ce8b637c0a3d1bb1b6b45e15df8b3ce'
    grades=read(P/'verified.json')['confirmation']
    assert grades['excluded']==9039 and grades['selected']==180
    for n in ('openings.py','opening-audit.json'):
        assert sha(P/'confirmation'/n)==read(P/'sha256.json')['confirmation/'+n]
        save(n,(P/'confirmation'/n).read_bytes())
    decision=read(F/'decision.json')
    j=decision['trial']
    assert j in ('d4','d5','d6') and decision['eligible']
    locked=read(F/'inputs.json')
    assert decision['lock']==sha(F/'inputs.json') and decision['control']==locked['arm']
    assert locked['arm'] in ('base','trial')
    compact=locked['arm']=='trial'
    assert compact==(pin!=BASE)
    label='compact Packed T13' if compact else 'Product 1024 T13'
    main='sage-ryzen-mainout' if compact else 'sage-main-product'
    meta=D/main/'provenance.json'
    c,t=[locked['engines'][k] for k in ('base',j)]
    assert c==read(meta)['file_sha256']==old['files']['trial' if compact else 'control']
    assert sorted(set(t)-set(c))==ADDED and not set(c)-set(t)
    assert sorted(k for k,v in t.items() if c.get(k)!=v)==CHANGED and t['weights.npz']==c['weights.npz']==W
    proof=['inputs.json','decision.json','cold-base-12.json']
    for n,h in decision['proofs'].items():
        path='report-'+n+'.json'
        d=read(F/path)
        assert sha(F/path)==h and d['lock']==decision['lock'] and d['selected']==(n==j)
        assert all(sha(F/key)==val for key,val in d['proof'].items())
        proof.extend([path,f'cold-{n}-12.json',f'compare-{n}.json'])
    assert list(sorted(decision['proofs']))==list(('d4','d5','d6')[:int(j[1])-3])
    for arm in ('base',j):
        cold=read(F/f'cold-{arm}-12.json')
        assert cold['under_30_s'] and cold['files']==locked['engines'][arm]
        assert all(sha(F/f'staging/cold-{arm}-12'/k)==v for k,v in cold['files'].items())
    checks={k:sha(F/k) for k in proof}
    save('qualification.json',(F/'decision.json').read_bytes())
    question=f'Does adding the quiet policy from depth {j[1]} to {label} score at least 183/360 points with paired randomization p <= 0.025?'
    s=region(src('prepare.py'),'FIT=D/','FILES=',f"""FIT=D/{F.name!r}
MAIN=D/{main!r}
PROVENANCE={sha(meta)!r}
CONTROL=TRIAL={W!r}
PIN={pin!r}
OPENINGS={sha(R/'openings.py')!r}
AUDIT={sha(R/'opening-audit.json')!r}
PROTOCOL={checks!r}
QUALIFICATION={sha(R/'qualification.json')!r}
SEED={SEED}
CHOICE={j!r}
QUESTION={question!r}
REPORT={RULE!r}
""")
    s=change(s,"assert result['eligible'] is True","assert result['eligible'] is True and result['trial']==CHOICE and result['lock']==PROTOCOL['inputs.json']")
    s=change(s,"        assert plan['threads']==1","        assert plan['question']==QUESTION and plan['report'].endswith(REPORT)\n        assert plan['threads']==1")
    s=region(s,'CHANGED=','    assert not set(c)',f"""CHANGED={CHANGED!r}


def check_pins(c,t):
    assert len(c)=={len(c)} and sorted(set(t)-set(c))=={ADDED!r}
""")
    s=region(s,"    t=read(FIT/","    pins={'control'",'''    lock=read(FIT/'inputs.json')
    assert c==lock['engines']['base']
    t=lock['engines'][CHOICE]
    check_pins(c,t)
    for k,files in [('base',c),(CHOICE,t)]:
        assert read(FIT/f'cold-{k}-12.json')['files']==files
        assert all(sha(FIT/f'staging/cold-{k}-12'/n)==h for n,h in files.items())
''')
    s=region(s,'question=','             arms=arms','question=QUESTION,\n')
    save('prepare.py',s)
    s=region(src('runner.py'),'CHANGED = ','HALF =',f"CHANGED = {tuple(CHANGED)!r}\n")
    s=region(s,'    sources=sorted','            assert src.resolve()',f"""    assert sorted(set(PINS['trial'])-set(PINS['control']))=={ADDED!r}
    for arm,path in paths.items():
        stage='base' if arm=='control' else {j!r}
        for f,h in PINS[arm].items():
            src=DATA/{F.name!r}/f'staging/cold-{{stage}}-12'/f
""")
    s=change(s,'net4-product-runtime',F.name)
    s=change(s,'Require all 360 games and at least 52% with a lower exact paired bootstrap endpoint above 50%.',RULE)
    save('runner.py',s)
    save('recount.py',change(src('recount.py'),'net4-product-runtime',F.name))
    s=change(src('referee.py'),BASE,pin)
    s=change(s,"    if tag=='trial':\n        import zpaired",f"""    if tag=='trial':
        import zpolicy,policy_core,geometry
        assert zsearch.guide is zpolicy.guide
        assert all(Path(x.__file__).resolve().parent==directory.resolve() for x in [zpolicy,policy_core,geometry])
        assert digest(directory/'policy.npz')=={t['policy.npz']!r}
    else:
        assert not hasattr(zsearch,'guide') and not (directory/'policy.npz').exists()
    if {compact}:
        import zpaired""")
    s=change(s,'Sage compact search with Packed vs Product 1024 T13',f'Sage quiet policy {j} vs {label}')
    save('referee.py',s)
    s=region(src('verify_inputs.py'),"for u in ('first'","for arm in p['files']:",f"""fit=D/{F.name!r}
inputs=read(fit/'inputs.json')
assert p['files']['control']==inputs['engines']['base']==read(D/{main!r}/'provenance.json')['file_sha256']
assert p['files']['trial']==inputs['engines'][{j!r}]
assert p['question']=={question!r} and p['report'].endswith({RULE!r})
assert p['source']['main']=={pin!r}
assert p['diagnostics']=={checks!r}
assert all(sha(fit/k)==v for k,v in p['diagnostics'].items())
assert p['weights']==dict.fromkeys(['control','trial'],{W!r})
""")
    s=change(s,'net4-product-runtime-reserve',P.name)
    s=change(s,"'net4-product-runtime'/'combined.json'",repr(F.name)+"/'decision.json'")
    s=change(s,'a43261d762746bc252f6360baa4b0fa3e534cdf005afd4e5850a01be3ffac682',sha(P/'previous.json'))
    s=change(s,'len(exclude)==8559','len(exclude)==9039')
    save('verify_inputs.py',s)
    s=src('MATCH.md')
    s=f"""# Quiet policy from depth {j[1]} at 120+0.5

Codex, Windows desktop Ryzen 5 5600XT. Compare the [quiet move policy](../product-policy-search-20261229/PLAN.md) to [{label}](https://github.com/NikodemSan/Sage/tree/{pin}). Both use value model {W}. The [cost study](../product-policy-cost-20261229/PLAN.md) determined the minimum depth in [qualification.json](qualification.json). The policy hash is {t['policy.npz']}. The changed files are {', '.join(CHANGED)}. See the [fresh starts](../product-policy-reserve-20261229/PLAN.md) and [frozen schedule](match/evidence/plan.json).

"""+s[s.index('## Decision'):s.index('Restore the [challenger]')]+f"""Restore the [two materialized players](../product-policy-cost-20261229/PLAN.md) in {F.name} with the archived technical measurements, [reserve](../product-policy-reserve-20261229/) in {P.name}, [earlier harness](../product-runtime-games-20261229/) in {O.name} and playing revision {pin} under {main}. Restore make.py in net4-product-policy-games and run python -B make.py {pin} in that directory or use the generated root files. """+s[s.index('Run python -B prepare.py order'):]
    s=change(s,'28122666',str(SEED))
    save('MATCH.md',s)

if __name__=='__main__':make(*sys.argv[1:])
