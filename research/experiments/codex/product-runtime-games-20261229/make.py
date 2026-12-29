"""Build a direct 120+0.5 comparison from the technical mirror and a new reserve."""
from pathlib import Path
import hashlib, json, sys

R=Path(__file__).resolve().parent
D=R.parent

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def save(n, b):
    dst=R/n
    if dst.suffix=='.py':
        compile(b,n,'exec')
    if dst.exists():
        assert dst.read_bytes()==b,n
    else:
        with dst.open('xb') as out:
            out.write(b)

def cut(s,a,b):
    i=s.index(a)
    return s[i:s.index(b,i)]

def splice(s,t,a,b):
    return change(s,cut(s,a,b),cut(t,a,b))

def change(s,before,after):
    assert s.count(before)==1,before[:40]
    return s.replace(before,after)

def build(old,fast,reserve,pub,group,seed):
    old,fast,reserve=map(Path,(old,fast,reserve))
    args=read(fast/'contest.json')
    assert fast.parent.resolve()==reserve.parent.resolve()==D
    fit=args['source']
    proof=read(D/fit/args['approval'].split('/')[0])
    field=args['approval'].split('/')[1]
    assert proof[field] is True
    w=read(fast/'first/evidence/plan.json')['weights']
    assert w==read(fast/'second/evidence/plan.json')['weights']
    assert not any((fast/p).is_file() for p in ('first-result.json','both-result.json'))
    chosen=reserve/'confirmation'
    exclusions=read(reserve/'previous.json')['excluded']
    assert len(set(exclusions))==len(exclusions)
    assert set(exclusions)==set(read(chosen/'opening-audit.json')['excluded'])
    save('qualification.json',(D/fit/args['approval'].split('/')[0]).read_bytes())
    for n in ('openings.py','opening-audit.json'):
        save(n,(chosen/n).read_bytes())
    for n in ('.gitattributes','launch_check.py','session.py','export_match.py',
              'readout.py','check_pgn.py'):
        save(n,(old/n).read_bytes())
    base=lambda n:(old/n).read_bytes().decode('utf-8-sig')
    trial=lambda n:(fast/n).read_bytes().decode('utf-8-sig')
    s,t=base('prepare.py'),trial('prepare.py')
    s=splice(s,t,'FIT=D/',"OPENINGS=")
    s=change(s,cut(s,'OPENINGS=','SEED='),f"""OPENINGS='{sha(R/'openings.py')}'
AUDIT='{sha(R/'opening-audit.json')}'
"""+cut(t,'PROTOCOL=','SEED=')+f"""QUALIFICATION='{sha(R/'qualification.json')}'
""")
    s=change(s,'SEED=27122603',f'SEED={int(seed)}')
    s=splice(s,t,'CHANGED=',"    pins={'control'")
    s=change(s,cut(s,"    assert result['games']==600","def order()"),f"""    assert result[{field!r}] is True


""")
    question=f"Does {args['label']} beat T13 by at least 183/360 points with paired randomization p <= 0.025?"
    s=change(s,cut(s,'question=','             arms=arms'),f"question={question!r},\n")
    save('prepare.py',s.encode())
    s=base('combine.py')
    s=change(s,"    decision='passes_competition_clock_test' if ci['score']>=.52 and ci['paired_95'][0]>.50 else 'does_not_clear_threshold'", """    # Conditional on pair margin magnitudes, enumerate both signs independently.
    coeff={0:1}
    for a in totals:
        m=abs(a-2)
        if m:
            new=Counter()
            for v,ways in coeff.items():
                new[v-m]+=ways
                new[v+m]+=ways
            coeff=new
    margin=sum(totals)-2*len(totals)
    num=sum(c for v,c in coeff.items() if v>=margin)
    den=sum(coeff.values())
    assert den==1<<sum(v!=2 for v in totals)
    ci.update(null_tail=num,null_total=den,paired_p=num/den)
    decision='passes_competition_clock_test' if points>=183 and num*40<=den else 'does_not_clear_threshold'""")
    save('combine.py',s.encode())
    s,t=base('runner.py'),trial('runner.py')
    s=splice(s,t,'CHANGED = ','HALF =')
    s=splice(s,t,'    sources=sorted','    audit=read_json')
    save('runner.py',change(s,'net4-product-dense-choices',fit).encode())
    save('recount.py',change(base('recount.py'),'net4-product-dense-choices',fit).encode())
    s,t=base('referee.py'),trial('referee.py')
    s=change(s,'f2d6dcae460be3047e4a1b96d6ddf2e575b484b0','023cdee3e20a1d7af3aa1855372ea0f28f8f5337')
    first="    if tag=='trial':" if args['head'] in ('walsh','packed') else '    if tag in NETWORKS:'
    s=change(s,cut(s,"    if tag=='trial':",'    assert increment == 500'),cut(t,first,'    assert increment == 100'))
    s=change(s,'Sage dense vs original Product 1024 T13','Sage '+args['label']+' vs Product 1024 T13')
    save('referee.py',s.encode())
    s=base('verify_inputs.py').replace('net4-product-dense-match',fast.name)
    s=change(s,'net4-product-third-reserve',reserve.name)
    s=change(s,'f6218f84fc6bd959e91618835362363fd277a55dc966335b4f4a2f9c6a55a844',sha(reserve/'previous.json'))
    s=change(s,'len(exclude)==7479',f'len(exclude)=={len(exclusions)}')
    s=change(s,"'threads','import_limit_ms'","'threads','import_limit_ms','dependencies'")
    s=change(s,cut(s,"assert sha(R/'qualification.json')","prev=D/"),f"""assert sha(R/'qualification.json')==sha(D/{fit!r}/{args['approval'].split('/')[0]!r})
""")
    save('verify_inputs.py',s.encode())
    s=base('MATCH.md')
    s=f"""# {args['label'].capitalize()} at 120+0.5 on Python 3.12

Codex, Windows desktop Ryzen 5 5600XT. One direct competition-clock test. The [engineering checks](qualification.json) and two unplayed development schedules establish file identity. No fast-match qualification. Use only [fresh openings](../{group}/PLAN.md) for evidence. See [plan.json](match/evidence/plan.json) for hashes and schedule.

The [Product 1024 T13 control](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) uses network {w['control']}. The [trial]({args['plan']}) uses {w['trial']}. The changed playing files are {', '.join(args['changes'])}.

## Decision fixed before play

Complete all 180 pairs. No interim decisions, replacements, evaluation adjudication or pooled results. Require at least 183 points from 360 games and one-sided paired randomization p at most 0.025. For each opening subtract one from trial points, multiply by two and keep the absolute value. Enumerate both signs of each nonzero magnitude by integer convolution. Count the inclusive upper tail at the observed signed sum. This assumes independent, exchangeable signs under equal play. Correlated openings could violate it. Report a separate paired 95% bootstrap interval. The [review](../portfolio-20261228/) explains why the test changed. Keep all prior decisions under their original rules.

Any timeout, illegal move, crash, fallback, invalid game, interrupted match or missing evidence blocks promotion. A pass supports replacing the playing build after packaging and legality checks. The shared Net 4 pin remains independent. This is one comparison on one desktop and a practical proxy for the competition field.

"""+s[s.index('## Conditions'):s.index('Restore the [fast')]+f"""Restore the [challenger]({args['plan']}) and {reserve.name} with previous.json. The unplayed reference plans in {fast.name} are only required to regenerate and independently compare the inputs before running a match. Reconstruct them with the archived screen generator and configuration. To regenerate this match from scratch run make.py with paths to the earlier [dense confirmation](../product-dense-confirm-20261227/), {fast.name}, {reserve.name}, then {pub}, {group} and {seed}. Alternatively restore these root scripts and immutable inputs. """+s[s.index('Run python -B prepare.py order'):]
    s=change(s,'27122603',str(seed))
    s=change(s,'retained in the grade','archived with the candidate')
    save('MATCH.md',s.encode())

if __name__=='__main__':
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    build(*sys.argv[1:])
