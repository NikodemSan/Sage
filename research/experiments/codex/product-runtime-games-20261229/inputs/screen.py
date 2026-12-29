"""Prepare fast paired games on the same Python as the long match, without launching."""
from pathlib import Path
import hashlib, json, shutil, sys

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def get(p, path):
    key, *parts = path.split('/')
    obj = read(p/key)
    for k in parts:
        obj = obj[k]
    return obj

def replace(s, a, b):
    assert s.count(a) == 1, a
    return s.replace(a,b)

def region(s, a, b, text):
    i = s.index(a)
    return s[:i] + text + s[s.index(b,i):]

def install(old, game):
    r = game.parent
    args = read(game/'contest.json')
    main = r/'sage-main-product'
    fit = r/args['source']
    path = fit/args['player']
    assert path.resolve().is_relative_to(r.resolve())
    assert sha(main/'provenance.json')=='7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
    c = read(main/'provenance.json')['file_sha256']
    t = get(fit,args['manifest'])
    assert get(fit,args['approval']) is True
    assert all(sha(main/n)==h for n,h in c.items())
    assert all(sha(path/n)==h for n,h in t.items())
    assert all((path/n).resolve().is_relative_to(path.resolve()) for n in t)
    checks = {n:sha(fit/n) for n in args['evidence']}
    assert all(args[n].split('/')[0] in checks for n in ('approval','manifest'))
    additions = ['zdense.py','zpaired.py'] if args['head']=='walsh' else (['zpaired.py'] if args['head']=='packed' else [])
    assert args['head'] in ('original','walsh','packed')
    assert len(c)==77 and set(t)==set(c)|set(additions)
    changed = sorted(k for k in t if c.get(k)!=t[k])
    assert changed==args['changes'] and changed
    pin = '023cdee3e20a1d7af3aa1855372ea0f28f8f5337'

    def load(n):
        return (old/n).read_bytes().decode('utf-8-sig')

    def put(n,s):
        if n in ('session.py','prepare.py','combine.py','readout.py','runner.py','launch_check.py'):
            # Windows embedded Python 3.12 does not prepend the script's parent.
            marker = 'from pathlib import Path'
            s = replace(s, marker, marker+'\nimport sys\nsys.path.insert(0,str(Path(__file__).resolve().parent))')
        s=s.replace('(3,14,2)','(3,12,10)')
        if n.endswith('.py'):
            compile(s,n,'exec')
        if (game/n).exists():
            assert (game/n).read_bytes()==s.encode(), n
        else:
            with (game/n).open('xb') as f:
                f.write(s.encode())

    for n in ('opening-audit.json','openings.py','.gitattributes'):
        if (game/n).exists():
            assert sha(old/n)==sha(game/n)
        else:
            shutil.copyfile(old/n,game/n)
    for n in ('launch_check.py','session.py','combine.py','export_match.py','readout.py'):
        put(n,load(n))
    s=replace(load('check_pgn.py'),"label in ('both','match')","label in ('first','both','match')")
    put('check_pgn.py',replace(s,'    scores={}',"    if label=='first': n,clock,logs=300,'10+0.1',[R/'first']\n    scores={}"))

    s=replace(load('prepare.py'),'net4-product-dense-choices',fit.name)
    s=region(s,"PIN='","OPENINGS=",f"PIN={pin!r}\n")
    s=region(s,"PROTOCOL=","SEED=",f"""PROTOCOL={checks!r}
TRIAL={t['weights.npz']!r}
""")
    s=region(s,'CHANGED=',"    assert not set(c)-set(t)",f"""CHANGED={changed!r}


def check_pins(c,t):
    assert len(c)==77 and sorted(set(t)-set(c))=={additions!r}
""")
    parts=args['manifest'].split('/')
    access=f"read(FIT/{parts[0]!r})"+''.join(f'[{k!r}]' for k in parts[1:])
    s=region(s,'    assert sha(MAIN/',"    pins={'control'",f"""    assert sha(MAIN/'provenance.json')==PROVENANCE
    c=read(MAIN/'provenance.json')['file_sha256']
    assert all(sha(MAIN/n)==h for n,h in c.items())
    checks=PROTOCOL
    assert all(sha(FIT/n)==h for n,h in checks.items())
    t={access}
    check_pins(c,t)
    assert all(sha(FIT/{args['player']!r}/n)==h for n,h in t.items())
""")
    s=region(s,"question=","             arms=arms",f"question={args['question']!r},\n")
    put('prepare.py',s)
    s=region(load('runner.py'),'CHANGED = ','HALF =',f'CHANGED = {tuple(changed)!r}\n')
    s=replace(s,'sorted(sources+["zdense.py","zpaired.py"])',f'sorted(sources+{additions!r})')
    s=replace(s,'DATA/"net4-product-dense-choices"/"stage"/"12"/f',f'DATA/{fit.name!r}/{args["player"]!r}/f')
    put('runner.py',replace(s,'net4-product-dense-choices',fit.name))
    put('recount.py',replace(load('recount.py'),'net4-product-dense-choices',fit.name))
    s=replace(load('referee.py'),'f2d6dcae460be3047e4a1b96d6ddf2e575b484b0',pin)
    if args['head']=='packed':
        s=region(s,"        import zpaired, zdense","    else:",'''        import zpaired
        assert hasattr(zsearch,'WORK_DTYPE')
        assert Path(zpaired.__file__).resolve().parent==directory.resolve() and zpaired.AVX2
        assert agent.ENGINE.w2.dtype.name=='int16' and agent.ENGINE.w2.shape==(8224,)
''')
    elif additions:
        s=replace(replace(s,'STRIDE==5152','STRIDE==5232'),'(41216,)','(41856,)')
    else:
        s=region(s,"    if tag=='trial':","        assert agent.ENGINE.w2.dtype.name=='float64'",'    if tag in NETWORKS:\n')
    s=replace(s,'Sage dense vs original Product 1024 T13','Sage '+args['label']+' vs Product 1024 T13')
    put('referee.py',s)
    s=region(load('MATCH.md'),'# Dense Product','## Spending decision',f"""# {args['question']}

Codex, Windows Ryzen 5 5600XT. [Candidate design and checks]({args['plan']}). Both halves frozen before any games. Compare [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/{pin}) to {args['label']}. The changed files are {', '.join(changed)}. Network SHA-256 {c['weights.npz']} for control and {t['weights.npz']} for trial. File hashes in first/pins.json and second/pins.json. The runtime now matches the previous competition-clock test. A different opponent, runtime or clock can change the result.

""")
    s=replace(s,'the [fresh 120+0.5 reserve](../product-third-reserve-20261227/PLAN.md)','a new independent 120+0.5 test')
    s=replace(s,'3.14.2, NumPy 2.4.3, Numba 0.64.0','3.12.10, NumPy 2.2.6, Numba 0.61.2')
    s=replace(s,'Cold import checked separately with 3.12 and 3.14.','Cold import checked separately with 3.12.')
    s=region(s,'Use sibling','In each eligible half',f"""Use sibling sage-main-product from the control commit. Restore {fit.name} and its {args['player']} player per the candidate plan and preserve the original evidence hashes. In a clean {game.name} with the archived root scripts, MATCH.md, openings.py and opening-audit.json run python -B prepare.py order, then freeze and verify in place of order. To regenerate those root scripts from scratch instead use contest.json and screen.py in the new directory, then run python -B screen.py PATH_TO_DENSE_MATCH using the [dense screen](../product-dense-match-20261227/) as template. """)
    put('MATCH.md',s)

if __name__=='__main__':
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    install(Path(sys.argv[1]),Path(__file__).resolve().parent)
