from pathlib import Path
import hashlib,json,shutil
R=Path(__file__).resolve().parent
C=R.parent/'net4-width512-pairs-cost'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
pins=json.loads((C/'sha256.json').read_bytes())
arms=['base','masks','hot','tags','trace','slim']
def copy(rel,out):
    assert sha(C/rel)==pins[rel]
    shutil.copyfile(C/rel,R/out)
def rep(s,a,b):
    assert s.count(a)==1
    return s.replace(a,b)
def edit(arm,s):
    if arm=='base':return s
    if arm=='masks':return rep(s,'if w1.shape[0]==PBASE+PCOUNT+1 and h==512:', 'if False:')
    if arm=='hot':return rep(s,'slot=pair_slot(bd,st,acc,w1)','slot=0')
    marker='        pair_refresh(bd,tag,acc[r,1],(i&1)*PWIDTH,w1)'
    if arm=='tags':return rep(s,marker,'        # no refresh')
    if arm=='trace':
        s=rep(s,marker,'        tag[523]+=1\n'+marker)
        s=rep(s,'    tag=acc[r,0]','    tag=acc[r,0]\n    tag[522]+=1')
        return rep(s,'            for j in range(first,n):','            aw[524]+=n-first\n            for j in range(first,n):')
    if arm=='slim':return rep(s,'PWIDTH=256','PWIDTH=64')
    raise KeyError(arm)
if __name__=='__main__':
    for name in ('pin.jsonl','counter8-verified.jsonl','roots.json','test.json'):copy(name,name)
    s=(C/'worker.py').read_text()
    assert sha(C/'worker.py')==pins['worker.py']
    s=rep(s,'int(arm==\'pairs\')','int(arm!=\'base\')')
    s=rep(s,"if arm=='pairs':assert pawns", "if arm!='base':assert pawns")
    s=rep(s,"        if sys.argv[2]=='2':","        if False:")
    s=rep(s,'    return row',"""    if arm=='trace':row['counters']=e.acc[130:,0,522:525].sum(0).tolist()
    return row""")
    (R/'worker.py').write_text(s)
    for a in arms:
        d=R/a
        d.mkdir()
        for f in ('zboard.py','zengine.py','sl_spec.py','agent.py','zsearch.py','weights.npz','zeval.py'):
            name=('base/' if a=='base' else 'pairs/')+f
            if f!='zeval.py':copy(name,a+'/'+f)
            else:
                assert sha(C/name)==pins[name]
                x=edit(a,(C/name).read_text())
                compile(x,f,'exec')
                (d/f).write_text(x)
    paths={p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.is_file() and p.suffix in ('.md','.py','.npz','.json','.jsonl')}
    with (R/'plan.json').open('x') as f:json.dump(dict(hashes=paths,arms=arms,cores=[0,2,4,6,8,10]),f,indent=1)
