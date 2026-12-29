"""Apply the verified competition harness to one change of weights."""
from pathlib import Path
import hashlib,json,sys,re
R=Path(__file__).resolve().parent
D=R.parent
F=D/'net4-product-new-ordinal-check'
O=D/'net4-product-runtime-games'
P=D/'net4-product-new-ordinal-reserve'
SEED=29122682
BASE='023cdee3e20a1d7af3aa1855372ea0f28f8f5337'
W='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
V='513a9b172dd1f2e5713b5a1e8593eee1cecbd366be0377b81ebac46dad1b0842'
ADDED=[]
CHANGED=['weights.npz']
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
    for n in ('.gitattributes','export_match.py',
              'readout.py','check_pgn.py','combine.py'):
        save(n,(O/n).read_bytes())
    src=lambda n:(O/n).read_bytes().decode('utf-8-sig')
    save('launch_check.py',change(src('launch_check.py'),'max_workers=len(PLAN["lanes"])','max_workers=1'))
    s=change(src('session.py'),'def main():',r'''def verify_one(cpu):
    from launch_check import read_json, sha, PLAN, affinity, utc_now, free_gib
    launch = read_json(OUT / "launch.json")
    plan_hash = sha(OUT / "plan.json")
    assert launch["pid"]==os.getpid() and launch["cores"]==list(LANES)
    ready = {}
    end = time.monotonic() + 75
    while len(ready) < 1:
        status = read_json(OUT / "job-status.json")
        if status["status"] not in ("launching", "running"):
            raise RuntimeError(status)
        if time.monotonic() > end:
            raise TimeoutError(f"Startup verified on {sorted(ready)}; see per-core logs")
        path = OUT / f"cpu{cpu}" / "match.jsonl"
        if not path.exists():
            time.sleep(1)
            continue
        with path.open(encoding="utf-8") as stream:
            lines = [stream.readline() for _ in range(4)]
        if not all(line.endswith("\n") for line in lines):
            time.sleep(1)
            continue
        setup, first_import, second_import, move = map(json.loads, lines)
        assert setup["event"] == "setup" and setup["cpu"] == cpu
        assert setup["plan_sha256"] == plan_hash
        scheduled = PLAN["schedule"][str(cpu)][0]
        for side, row in zip(("white", "black"), (first_import, second_import)):
            assert row["event"] == "init" and row["accepted"] and row["error"] is None, row
            assert row["engine"] == scheduled[side] and row["pair"] == scheduled["round"]
        assert move["event"] == "move" and move["failure"] is None and move["pair"] == scheduled["round"], move
        assert move["request"]["fen"] == scheduled["fen"]
        mask = affinity(setup["pid"])
        assert mask == 1 << cpu
        ready[cpu] = dict(pid=setup["pid"], affinity_mask=mask, round=move["pair"],
                          opening=scheduled["opening"], first_move=move["response"]["move"],
                          imports_ms={row["engine"]: row["elapsed_ms"] for row in (first_import, second_import)})
    return dict(**ready[cpu],utc=utc_now(),free_gib=free_gib())

def main():''')
    s=region(s,"    assert free_gib()>4.5","if __name__==",r'''    while free_gib()<2.5:
        time.sleep(15)
    for a in ('control','trial'):
        subprocess.run(child('session.py','warm',a),cwd=ROOT,check=True,creationflags=FLAGS)
    while free_gib()<2.5:
        time.sleep(15)
    preflight()
    assert read(OUT/'preflight-host.json')['minimum_free_gib']>1.75
    from launch_check import free_gib, utc_now
    job=dict(pid=os.getpid(),cores=LANES)
    runner.json_file(OUT/'launch.json',job)
    status(status='running',**job)
    ready={}
    def headroom():
        initial=time.monotonic()
        while True:
            for p in jobs:
                if p.poll() not in (None,0):raise RuntimeError('prior worker failure')
            available=free_gib()
            if available<2.50:
                time.sleep(15)
                initial=time.monotonic()
                continue
            if time.monotonic()-initial>=12:return available
            time.sleep(1)

    with ExitStack() as stack:
        jobs=[]
        try:
            for cpu in LANES:
                before=headroom()
                log=stack.enter_context((OUT/f'cpu{cpu}-job.log').open('xb'))
                p=subprocess.Popen(commands('run',cpu),cwd=ROOT,stdout=log,
                                  stderr=subprocess.STDOUT,creationflags=FLAGS)
                jobs.append(p)
                ready[cpu]=verify_one(cpu)
                ready[cpu]['before_gib']=before
                assert ready[cpu]['pid']==p.pid
                print('Started lane',cpu,ready[cpu]['utc'],'available GiB',round(ready[cpu]['free_gib'],2),flush=True)
            state=read(OUT/'job-status.json')
            assert state==dict(status='running',pid=os.getpid(),cores=list(LANES))
            runner.json_file(OUT/'launch-verification.json',dict(utc=utc_now(),supervisor=state,
                      plan_sha256=runner.sha(OUT/'plan.json'),first_move_by_cpu=ready,free_gib=free_gib()))
            print('All six lanes confirmed',flush=True)
        finally:
            codes=[p.wait() for p in jobs]
        if any(codes):
            status(status='worker_failure',codes=codes)
            raise RuntimeError(codes)
    status(status='replaying',**job)
    verify()
''')
    save('session.py',s)
    assert sha(P/'previous.json')==read(P/'sha256.json')['previous.json']
    assert read(P/'previous.json')['prior']=='57962ce9d6771f9c526938487329cbb3a5334556549b6ed9a9f20f8df68ff060'
    grades=read(P/'verified.json')['confirmation']
    assert grades['excluded']==9519 and grades['selected']==180
    for n in ('openings.py','opening-audit.json'):
        assert sha(P/'confirmation'/n)==read(P/'sha256.json')['confirmation/'+n]
        save(n,(P/'confirmation'/n).read_bytes())
    decision=read(F/'decision.json')
    j=decision['trial']
    assert j=='trial' and decision['eligible'] and decision['pin']==pin
    locked=read(F/'inputs.json')
    assert decision['lock']==sha(F/'inputs.json') and pin==locked['pin']
    policy=locked['policy']
    assert decision['control']==('d6' if policy else 'base')
    label='compact Packed T13'+(' with the quiet policy' if policy else '')
    main='sage-ryzen-mainout'
    meta=D/main/'provenance.json'
    c,t=[locked['engines'][k] for k in ('base',j)]
    assert c==read(meta)['file_sha256'] and locked['main']==sha(meta)
    assert set(c)==set(t) and len(c)==(82 if policy else 78)
    assert sorted(k for k in t if t[k]!=c[k])==CHANGED and t['weights.npz']==V and c['weights.npz']==W
    assert ('policy.npz' in c)==policy
    assert all(sha(D/main/k)==v for k,v in c.items())
    proof=['inputs.json','decision.json','PLAN.md','build.py','oracle.py','play.py','cold.py','resource_lane.py']
    for k,h in decision['proofs'].items():
        assert sha(F/k)==h
        proof.append(k)
    cold=read(F/'cold-trial-12.json')
    assert cold['under_30_s'] and cold['files']==t and cold['input']==decision['lock']
    assert read(F/'oracle-trial-12.json')['lock']==decision['lock']
    assert all(sha(F/'staging/cold-trial-12'/k)==v for k,v in t.items())
    checks={k:sha(F/k) for k in proof}
    save('qualification.json',(F/'decision.json').read_bytes())
    question=f'Does substituting the ordinal weights in {label} score at least 183/360 points with paired randomization p <= 0.025?'
    s=region(src('prepare.py'),'FIT=D/','FILES=',f"""FIT=D/{F.name!r}
MAIN=D/{main!r}
PROVENANCE={sha(meta)!r}
CONTROL={W!r}
TRIAL={V!r}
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
    for k,files in [(CHOICE,t)]:
        assert read(FIT/f'cold-{k}-12.json')['files']==files
        assert all(sha(FIT/f'staging/cold-{k}-12'/n)==h for n,h in files.items())
''')
    s=region(s,'question=','             arms=arms','question=QUESTION,\n')
    save('prepare.py',s)
    s=region(src('runner.py'),'CHANGED = ','HALF =',f"CHANGED = {tuple(CHANGED)!r}\n")
    s=region(s,'    sources=sorted','            assert src.resolve()',f"""    assert sorted(set(PINS['trial'])-set(PINS['control']))=={ADDED!r}
    for arm,path in paths.items():
        source=DATA/{main!r} if arm=='control' else DATA/{F.name!r}/'staging/cold-trial-12'
        for f,h in PINS[arm].items():
            src=source/f
""")
    s=change(s,'net4-product-runtime',F.name)
    s=change(s,'Require all 360 games and at least 52% with a lower exact paired bootstrap endpoint above 50%.',RULE)
    save('runner.py',s)
    save('recount.py',change(src('recount.py'),'net4-product-runtime',F.name))
    s=change(src('referee.py'),BASE,pin)
    extra=''
    if policy:
        extra=f"""    import zpolicy,policy_core,geometry
    assert zsearch.guide is zpolicy.guide
    assert all(Path(x.__file__).resolve().parent==directory.resolve() for x in [zpolicy,policy_core,geometry])
    assert digest(directory/'policy.npz')=={c['policy.npz']!r}
"""
    else:
        extra="    assert not hasattr(zsearch,'guide') and not (directory/'policy.npz').exists()\n"
    s=region(s,"    if tag=='trial':\n        import zpaired","    assert increment == 500",extra+"""    import zpaired
    assert hasattr(zsearch,'WORK_DTYPE')
    assert Path(zpaired.__file__).resolve().parent==directory.resolve() and zpaired.AVX2
    assert agent.ENGINE.w2.dtype.name=='int16' and agent.ENGINE.w2.shape==(8224,)
""")
    s=change(s,'Sage compact search with Packed vs Product 1024 T13',f'Sage ordinal vs {label}')
    save('referee.py',s)
    s=region(src('verify_inputs.py'),"for u in ('first'","for arm in p['files']:",f"""fit=D/{F.name!r}
inputs=read(fit/'inputs.json')
assert p['files']['control']==inputs['engines']['base']==read(D/{main!r}/'provenance.json')['file_sha256']
assert p['files']['trial']==inputs['engines'][{j!r}]
assert p['question']=={question!r} and p['report'].endswith({RULE!r})
assert p['source']['main']=={pin!r}
assert p['diagnostics']=={checks!r}
assert all(sha(fit/k)==v for k,v in p['diagnostics'].items())
assert p['weights']==dict(control={W!r},trial={V!r})
""")
    s=change(s,'net4-product-runtime-reserve',P.name)
    s=change(s,"'net4-product-runtime'/'combined.json'",repr(F.name)+"/'decision.json'")
    s=change(s,'a43261d762746bc252f6360baa4b0fa3e534cdf005afd4e5850a01be3ffac682',sha(P/'previous.json'))
    s=change(s,'len(exclude)==8559','len(exclude)==9519')
    save('verify_inputs.py',s)
    s=src('MATCH.md')
    s=f"""# New ordinal comparison at 120+0.5

Codex, Windows desktop Ryzen 5 5600XT. Does the [fourth ordinal export](../product-ordinal-fit-20261228/) improve on [{label}](https://github.com/NikodemSan/Sage/tree/{pin})? Only weights.npz changes, from {W} to {V}. [Technical record](../product-new-ordinal-check-20261229/) and [qualification](qualification.json). No part of the interrupted earlier test enters the decision. [Fresh starts](../product-new-ordinal-reserve-20261229/) and [frozen plan](match/evidence/plan.json).

"""+s[s.index('## Decision'):s.index('Restore the [challenger]')]+f"""Restore the [ordinal comparison](../product-new-ordinal-check-20261229/PLAN.md) as {F.name} with the archived inputs, cold and oracle measurements. Restore [the reserve](../product-new-ordinal-reserve-20261229/) as {P.name}, [original harness](../product-runtime-games-20261229/) as {O.name} and player {pin} in {main}. Run python -B make.py {pin} from net4-product-new-ordinal-games with this script, or use the generated root files. """+s[s.index('Run python -B prepare.py order'):]+"""\nThe six API smoke tests run sequentially to limit peak RAM. Require more than 1.75 GiB free throughout the sampled smoke tests. Start each fixed lane after at least 12 s at 2.50 GiB free or above. Workers can start at different times as memory permits. The data, order, opponent and assigned core are frozen before launch. Wait for all six workers and replay every game. A worker failure invalidates the test.\n"""
    s=change(s,'28122666',str(SEED))
    save('MATCH.md',s)

if __name__=='__main__':make(*sys.argv[1:])
