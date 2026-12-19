from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,obj):
    with p.open('x',encoding='utf8') as f:json.dump(obj,f,indent=2)
if __name__=='__main__':
    src=R.parent/'net4-movegen-occupancy'
    plan=read(src/'plan.json')
    assert plan['source']=='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38'
    target=R/'engine'
    target.mkdir()
    for fn,h in plan['engines']['pin'].items():
        p=src/'engines'/'pin'/fn
        assert sha(p)==h
        (target/fn).write_bytes(p.read_bytes())
    names='probes hits cutoffs qprobes qhits qcutoffs stores replacements deep_replaced protected same_retained fills'.split()
    # Counters occupy a reserved tail, never mapped to an entry.
    p=target/'zsearch.py'
    s=p.read_text(encoding='utf8')
    assert s.count('key & TT_MASK')==4 and s.count('return tt_score')==2
    s=s.replace('key & TT_MASK','key & (((tt.size - 12) >> 1) - 1)')
    def before(token,line):
        global s
        assert s.count(token)==1,token
        s=s.replace(token,line+'\n'+token)
    before('    tt_hit = tt_match(tt, idx, key)','    tt[-4] += 1')
    before('    if excluded == 0 and tt_match(tt, idx, key):','    if excluded == 0: tt[-1] += 1')
    before('    if tt_hit:\n        data = tt[2 * idx + 1]','    if tt_hit: tt[-5] += 1')
    before('        tt_depth = int((data >> 37) & 0xFF)','        tt[-2] += 1')
    a,b,c=s.split('                return tt_score')
    s=a+'                tt[-6] += 1\n                return tt_score'+b+'                tt[-3] += 1\n                return tt_score'+c
    before('            return\n        if move == 0:', '            tt[-11] += 1')
    before('        # a different position searched much deeper', '        tt[-10] += 1')
    before('    tt[2 * idx] = (key & KEY_HI) | (raw_eval & 0xFFFF)', '''    tt[-7] += 1
    if old == 0:
        tt[-12] += 1
    elif not tt_match(tt,idx,key):
        tt[-8] += 1
        if old_depth >= 8: tt[-9] += 1''')
    p.write_bytes(s.encode())
    p=target/'zengine.py'
    s=p.read_text(encoding='utf8')
    assert s.count('assert size == zs.TT_SIZE')==1
    s=s.replace('assert size == zs.TT_SIZE','assert tt_bits in (22,23,24,25)').replace('np.zeros(2 * size,','np.zeros(2 * size + 12,')
    p.write_bytes(s.encode())
    cases=src/'fixed-cases.json'
    fixture=src/'raw/fixed-0-0.json'
    assert sha(cases)==plan['fixed_cases_sha256']
    ref=read(fixture)
    assert ref['arm']=='pin' and ref['plan_sha256']==sha(src/'plan.json')
    ext=R.parent/'net4-occupancy-v9-120p05'/'evidence'
    inputs=[]
    for j,lane in enumerate(sorted(read(ext/'SUMMARY.json')['lanes'],key=lambda l:l['cpu'])):
        p=ext/('cpu'+str(lane['cpu']))/'match.jsonl'
        assert sha(p)==lane['hashes'][p.name]
        hist=[]
        for m in map(json.loads,p.read_bytes().splitlines()):
            if m['event']=='move':hist.append([m['request']['fen'],m['engine']=='pin',m['response']['move']])
            if m['event']=='game':
                if 'pin' in (m['white'],m['black']) and (m['white']=='pin')==(j%2==0) and len(hist)>=16:
                    inputs.append(dict(cpu=lane['cpu'],pair=m['pair'],digest=sha(p),history=hist[:16]))
                    break
                hist=[]
    assert len(inputs)==len({g['history'][0][0] for g in inputs})==6
    write(R/'plan.json',dict(source=plan['source'],pin=plan['engines']['pin'],counters=names,
        files={str(p.relative_to(R).as_posix()):sha(p) for p in [*target.iterdir(),R/'worker.py',R/'prepare.py',R/'guard.py',R/'PLAN.md']},
        parity=dict(case=read(cases)[0],expected=ref['rows'][0]['iterations']),depth=18,sizes=[128,256,512,64],games=inputs))

