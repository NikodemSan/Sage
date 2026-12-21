"""Prepare one strictly local optimization on absolute scores. Run once without torch."""
from pathlib import Path
import ast,hashlib,json
R=Path(__file__).resolve().parent
S=R.parent/'net4-sibling-train'
pins={
 'recipe.py':'f252b404ad2d85268ea4624d0f29f5c89dcb1ffd8200520d0f52f8e773300f05',
 'train.py':'ec15a9363eac48a61c56a603e9b615e6d96372f94ebb51540320835632484258',
 'rank.py':'71e029c91d723110c5cf5398410fffd7ae4368152029a2c4f3abdf293e07263d',
 'verify.py':'122238bebab9c45468335f32410a7f82d01a98bdf4a4184a7894e279d8b4e14d',
 'selftest.py':'ef8047a991b832a8b69118da8f959779e68daa249019e35aae33e3da92c5ff12'}
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def splice(s,a,b,x):
    i=s.index(a);j=s.index(b,i)
    return s[:i]+x+s[j:]
def make():
    assert all(sha(S/f)==h for f,h in pins.items()) and not (R/'run').exists()
    files={f:(S/f).read_text(encoding='utf-8') for f in pins}
    s=files['recipe.py']
    s=once(s,'Fixed sibling comparison pilot','Absolute-score continuation')
    s=once(s,'def data(audit=False):','def quiet_data(audit=False):')
    s=once(s,'def pins():',"""    import values
    values.check()

def data(audit=False):
    import values
    return values.data(audit)

def pins():
    import values""")
    s=once(s,'    return dict(files={p.relative_to(W).as_posix()',"""    files.extend(values.files())
    return dict(objective='absolute deployed Lichess value and original replay',mix=values.SHUFFLE,
                bootstrap=values.BOOT,files={p.relative_to(W).as_posix()""")
    files['recipe.py']=s
    files['train.py']=once(files['train.py'],'sibling pilot','absolute-score pilot')
    files['train.py']=once(files['train.py'],"result=preflight(sets,excluded,env)","""result=preflight(sets,excluded,env)
        assert result['actual_steps']==465 and result['peak_mib']<4096""")
    s=files['rank.py']
    s=once(s,'archive centipawn comparisons','absolute archive labels')
    s=splice(s,'        delta=y[1::2]','    def evaluate(self',"""        # The cp column is always signed for the side to move at the endpoint.
        target_archive=torch.sigmoid(x[:,32].float()/r.TEMPERATURE)
        label=(torch.sigmoid(y/r.TEMPERATURE)-target_archive).square().sum()/r.REPLAY
        return torch.stack((.5*(absolute+label),absolute,label))

""")
    s=splice(s,'    q=(ref[:2*n]','    torch.testing.assert_close(score',"""    scaled=ref[:2*n]*torch.from_numpy(scale).cuda()
    archived=torch.from_numpy(data[:,32].copy()).cuda().float()
    # Independent dense source=1 path without using the binpack label conversion.
    comp=t.nc.loss_fn(scaled,archived,torch.zeros_like(archived),torch.ones_like(archived),t.LAM)
    comp=comp*(2*n/r.REPLAY)
    goal=.5*(orig+comp)
""")
    s=once(s,'sibling_score_factor=1','archive_score_factor=1,shuffle=20122625')
    s=once(s,'relative Lichess MultiPV child scores','absolute Lichess MultiPV scores after 1,2,4,6 plies')
    files['rank.py']=s
    files['verify.py']=splice(files['verify.py'],'def compare(sets,','def final(sets,',
        (R/'compare.inc').read_text().strip()+'\n\n')
    s=files['selftest.py'].replace('r.data(','r.quiet_data(').replace('must_stop(r.data,','must_stop(r.quiet_data,')
    s=once(s,"    guards()",'''    import values as v
    guards()
    r.check_source_gates()
    pairs=np.array([[100,20],[-30,50],[10,100],[50,-50]],np.int32)
    first=np.array([[0,1],[2,1],[0,0],[2,1]],np.int32)
    assert np.array_equal(v.loss_arrays(pairs,first)['cost'],[80.,80.,45.,0.])
    assert np.array_equal(v.loss_arrays(pairs[:,::-1],first[:,::-1])['cost'],[80.,80.,45.,0.])
    a=v.metrics(np.tile(pairs,(16,1)),np.tile(first,(16,1)),np.tile(pairs,(16,1)),np.repeat(np.arange(16),4))
    assert a['cost']['gain']==51.25 and a['cost']['interval']==[51.25,51.25]
    src,deny=r.data(audit=True)
    rows=src['train']['rows']
    assert len(deny)==5745196 and len(rows)==1901669 and len(src['holdout']['rows'])==123294
    assert int((rows[:,0,32]>rows[:,1,32]).sum())==366063
    assert r.steps(len(rows))==465 and len(rows)%4096==1125
    meta=r.read(v.S/'prepared.json')['holdout']
    x,y,z=[v.arr(meta[name])[:12].copy() for name in ('rows','keys','source')]
    v.validate_pv(x,y,z)
    must_stop(v.validate_pv,x[:,::-1].copy(),y,z)
    x[2,0,33]=7
    must_stop(v.validate_pv,x,y,z)
    assert r.pins()['bootstrap']==20122626''')
    files['selftest.py']=s
    for f,s in files.items():ast.parse(s,f)
    for f,s in files.items():
        if (R/f).exists():assert (R/f).read_text()==s
        else:(R/f).open('x',encoding='utf8',newline='\n').write(s)
    used=[*files,'adapt.py','values.py','compare.inc','PLAN.md']
    record={'parent':pins,'output':{f:sha(R/f) for f in used}}
    dest=R/'parent.json'
    if dest.exists():assert json.loads(dest.read_bytes())==record
    else:dest.open('x',encoding='ascii',newline='\n').write(json.dumps(record,indent=2,sort_keys=True)+'\n')
    print('created local trainer',sha(dest))
if __name__=='__main__':make()
