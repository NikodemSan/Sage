"""Validate archived traces and build integrity inventory. No engine searches."""
from score import *
from itertools import product
def pilot_check():
    check()
    deep=read(R/'deep-plan.json')
    assert deep['script']==sha(R/'deep.py')
    for j,u in sum(deep['lanes'],[]):
        x=read(R/'deep'/f'{j}-{u}.json')
        assert x['position']==j and x['move']==u
        assert all(x['scores'][d]==v for d,v in read(R/'grades'/f'{j}-{u}.json')['scores'].items())
        for v in x['scores'].values():
            b=chess.Board(deep['cases'][j]['fen'])
            for m in v['pv']:b.push_uci(m)
            assert v['pv'][0]==u and sum(v['wdl'])==1000
    pilot=read(R/'plan.json')
    orig=read(R.parent/'net4-pawn-key-v9-120p05/evidence/plan.json')['files']['pawn-key']
    assert all(orig[f]==h for f,h in pilot['pin'].items())
def report():
    pilot_check()
    cases,perf=inputs()
    pp=read(P)
    for n in ['grades','deep']:
        assert sha(R/'score.py')==read(O/(n+'.json'))['script']
    raw=(O/'128'/'zsearch.py').read_bytes()
    for s in SIZES:
        assert (O/s/'zsearch.py').read_bytes()==raw.replace(b'TT_BITS = 23',b'TT_BITS = '+str(int(s).bit_length()+15).encode())
        for f,h in pp['files'][s].items():
            if f!='zsearch.py':assert pp['files']['128'][f]==h
    assert len(set(c['fen'] for c in cases))==60
    review(cases,perf)
    x=read(O/'summary.json')
    print('timing and memory')
    for s,p in perf.items():
        print(s, *[round(p[k],3) for k in ['init','peak','commit','nps','meanDepth','avg_ms','maximum_ms','min_ms','cpu_frac','partial','repeat_changes']])
    print('checked PV records',x['verified_pvs'])
    for s,q in x['quality'].items():
        print(s,q['changed'],q['24']['gains'],q['24']['losses'],'D24 D28*',round(q['24']['mean'],4),round(q['sensitivity']['mean'],4),
            'omit range',round(min(q['24']['omit']),4), round(max(q['24']['omit']),4))
        print('by game', [round(z,3) for z in q['24']['bygame']])
        for j in range(60):
            a,b=(r[j] for r in q['24']['deltas'])
            if max(abs(a),abs(b))>=5:
                print(j,a,b,[r[j] for r in q['sensitivity']['deltas']])
def manifest():
    def keep(p):
        t=p.relative_to(R)
        return not set(t.parts).intersection({'preflight-source','cache','__pycache__','syzygy','development-log'}) and p.suffix in {'.json','.md','.py','.log'} and t.name!='manifest.json'
    result={p.relative_to(R).as_posix():sha(p) for p in sorted(R.rglob('*')) if p.is_file() and keep(p)}
    path=R/'manifest.json'
    if path.exists():assert read(path)==result
    else:write(path,result)
    print('files verified',len(result))
if __name__=='__main__':
    report()
    manifest()

