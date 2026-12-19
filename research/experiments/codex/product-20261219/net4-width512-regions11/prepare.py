from pathlib import Path
import hashlib, json, subprocess, shutil
import numpy as np
R=Path(__file__).resolve().parent
repo=R.parent/'sage-public-research'
joint=R.parent/'net4-width512-joint'
pin='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def region(s,k):
    if k==11:
        if s==6:return 8
        if s==7:return 9
        if 12<=s<=15:return 10
    return 2*(s//16)+(s%8//4)
def prepare():
    model=joint/'timing/pin/weights.npz'
    assert sha(model)=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    for src in [R.parent/'net4-width512/Stage1/sample.json',joint/'test.json',joint/'timing/pin.jsonl']:
        shutil.copyfile(src,R/src.name)
    assert sha(R/'sample.json')=='2574c69a80365885202b0014fae34f6c0059d48cec56d8743146e5b9b0ca59ba'
    srcs={f:subprocess.check_output(['git','-C',str(repo),'show',pin+':sage_epyc/'+f]) for f in ('zengine.py','zeval.py','sl_spec.py','zboard.py','zsearch.py','agent.py')}
    z=dict(np.load(model,allow_pickle=False))
    m=json.loads(str(z['metadata']))
    expr='2*(rank//2)+(file//4)+(1-(rank+7)//8)*(7*(file//6)+file//7)+9*((rank+7)//8-(rank+6)//8)*(file//4)'
    for s in range(64):
        assert eval(expr,{'__builtins__':{}},{'file':s%8,'rank':s//8})==region(s,11)
    m['contract'].update(inputs=8448,king_buckets=11,name='sage-k11-h512-cloned-timing-only',king_region=expr)
    m['timing_only']={'original':sha(model),'cloned_region':1}
    z['metadata']=np.array(json.dumps(m))
    w=z['w1']
    assert w.shape==(6145,512) and w.dtype==np.int16
    z['w1']=np.concatenate([w[:-1]]+[w[768:1536]]*3+[w[-1:]])
    for k in (8,11):
        d=R/f'k{k}'
        d.mkdir()
        for f,b in srcs.items():(d/f).write_bytes(b)
        if k==8:shutil.copyfile(model,d/'weights.npz')
        else:np.savez(d/'weights.npz',**z)
        # Counter runs use a private extra accumulator row, outside every search ply.
        c=R/f'counter{k}'
        shutil.copytree(d,c)
        f=c/'zeval.py'
        code=f.read_text()
        for token,line in [('    if acc[ply,side,h]: return','    acc[-1,side,0]+=1'),
                            ('        rebuild_side(bd,acc,ply,side,w1); return','        acc[-1,side,1]+=1\n        acc[-1,side,2]+=acc[ply,0,h+15]\n        acc[-1,side,3+acc[ply,side,h+1]]+=1')]:
            assert code.count(token)==1
            code=code.replace(token,line+'\n'+token)
        f.write_text(code)
    cases=json.loads((R/'sample.json').read_bytes())['cases']
    roots=[]
    for i in range(48):
        g=cases[5*(i%24)+(2 if i>=24 else 0)]
        pick=g['picks'][i%6 if i<24 else i%2]
        roots.append(dict(i=i,fen=pick['fen'],moves=g['history'][:pick['ply']]))
    assert len(set(x['fen'] for x in roots))==48
    (R/'roots.json').write_text(json.dumps(roots,indent=1))
    hashes={p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.is_file() and p.name not in ['worker.py','run.py','report.py']}
    (R/'inputs.json').write_text(json.dumps(dict(pin=pin,hashes=hashes),indent=2))
    print(pin,sha(R/'k11/weights.npz'),len(roots))
if __name__=='__main__':prepare()
