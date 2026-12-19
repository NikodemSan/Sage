"""Create the one 11-region trainer from the unmodified local width512 files."""
from pathlib import Path
import json, hashlib, numpy as np
from textwrap import dedent
R=Path(__file__).resolve().parent
base=R.parent/'net4-width512'
assert not any((R/f).exists() for f in ['ready.json','pipeline.json','fast/run-4'])
def source(f):
    p=base/f
    manifest=json.loads((p.parent/'ready.json').read_bytes())
    assert hashlib.sha256(p.read_bytes()).hexdigest()==manifest['files'][p.name]
    return p.read_text()
def save(f,s):
    (R/f).write_text(s,encoding='utf-8',newline='\n')
with np.load(R.parent/'net4-width512-regions11/k11/weights.npz',allow_pickle=False) as clone:
    expr=json.loads(str(clone['metadata']))['contract']['king_region']
s=source('nnue_common.py')
s=s.replace('    if kb == 16: return 4','''    if kb == 11:
        base=2*(sq//16)+(sq%8//4)
        return np.select([sq==6, sq==7, (sq>=12)&(sq<=15)], [8,9,10], default=base)
    if kb == 16: return 4''')
s=s.replace("{1: '0', 16:","{1: '0', 11: "+repr(expr)+", 16:")
save('nnue_common.py',s)
s=source('fast/sparse.cu').replace('6144','8448')
s='''// Side-relative square after Black rank flip.
__device__ __forceinline__ int region11(int s) {
    if(s==6)return 8;
    if(s==7)return 9;
    if(s>=12 && s<=15)return 10;
    return 2*(s/16)+(s%8)/4;
}
'''+s
for k in ['wk','bk']:s=s.replace('('+k+'/16*2+'+k+'%8/4)','region11('+k+')')
assert s.count('region11(')==3
save('fast/sparse.cu',s)
save('fast/sparse.py',source('fast/sparse.py').replace('6144','8448'))
save('fast/worker.py',source('fast/worker.py').replace('kb=8,hidden=512','kb=11,hidden=512'))
s=source('train_cuda.py').replace('nc.Tables(\'cuda\')',"nc.Tables('cuda',kb=11)").replace('(6145,512)','(8449,512)')
s=s.replace('os.chdir(ROOT)',"os.chdir(ROOT)\nos.environ['SAGE_NUMBA_CACHE']='0'")
save('train_cuda.py',s)
# zeval compiles KING_REGION from the metadata in its own directory at import.
s=source('parity.py').replace('    import zboard as zb,zeval as ze','    import zboard as zb\n    ze=load_eval(path)')
s=s.replace("def measure(",'''def load_eval(path):
    import importlib.util, tempfile, shutil, os
    os.environ['SAGE_NUMBA_CACHE']='0'
    here=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(dir=here) as tmp:
        p=Path(tmp)/'zeval.py'
        shutil.copyfile(here/'zeval.py',p)
        shutil.copyfile(path,p.with_name('weights.npz'))
        spec=importlib.util.spec_from_file_location('probe_'+Path(tmp).name,p)
        ze=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ze)
    import nnue_common as nc
    with np.load(path,allow_pickle=False) as z:
        kb=(z['w1'].shape[0]-1)//768
        contract=json.loads(str(z['metadata']))['contract']
        assert contract['king_buckets']==kb and contract['inputs']==kb*768
    assert np.array_equal(ze.KING_REGION,nc.region_np(np.arange(64),kb))
    assert all(ze.region(i,kb)==ze.KING_REGION[i] for i in range(64))
    return ze
def measure(''')
save('parity.py',s)
s=source('deltas.py').replace('import zboard as zb, zeval as ze',"os.environ['SAGE_NUMBA_CACHE']='0'\nimport zboard as zb, parity").replace('sha=hashlib','ze=parity.load_eval(weights)\nsha=hashlib')
s=s.replace('(6145,512)','(8449,512)').replace('assert ze.KING_REGION.tolist()==[2*(i//16)+i%8//4 for i in range(64)]',"""assert set(ze.KING_REGION)==set(range(11))
head=np.ascontiguousarray(z['w2'],dtype=np.float64)
def score(a,ply):
    return ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,a,ply,w1,head,np.int32(z['b2']))""")
s=s.replace("        counts['legal']+=1","        assert score(acc,1)==score(ref,0),(fen,uci)\n        counts['legal']+=1")
save('deltas.py',s)
s=source('assess.py').replace('kb=8,hidden=512','kb=11,hidden=512')
s=s.replace("arms={'epoch4':ref,'h256_812m':small,'h512_812m':path}", """wide=R.parent/'net4-width512/fast/run-4/epoch-4.npz'
assert t.sha(wide)=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
arms={'epoch4':ref,'h256_812m':small,'h512_812m':wide,'h512_k11':path}""")
save('assess.py',s)
s=source('pipeline.py').replace('kb=8,hidden=512','kb=11,hidden=512').replace("'h512_812m'}","'h512_812m','h512_k11'}")
save('pipeline.py',s)
s=source('seal.py').replace("['nnue_common.py','sl_spec.py'","['sl_spec.py'")
s=s.replace("    files+=['../net4-scale812", """    wide='../net4-width512/fast/run-4/epoch-4.npz'
    assert sha(ROOT/wide)=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    assert pf['synthetic_rows']==16384 and pf['control_exact']==837
    files+=[wide,'../net4-scale812""").replace('width=512,epochs=4','width=512,regions=11,epochs=4')
save('seal.py',s)
s=source('preflight.py').replace('kb=8,hidden=512','kb=11,hidden=512')
s=s[:s.index('    original=')]+s[s.index('    m=t.read('):]
s=s.replace('    # Smaller chunks',"""    # Compare feature indices for every pair of relative king squares and both turns.
    fixture=batch(0).clone()
    a=torch.arange(t.BATCH,device='cuda')
    fixture[:,34]=((a%64)+256*((a//64)%64)).short()
    fixture[:,35]=(a//4096%2).short()
    f=base.unpack(torch.nn.functional.pad(fixture,(4,0)))
    g=speed.unpack(fixture)
    assert all(torch.equal(q,r) for q,r in zip(f,g))
    assert all(0<=int(q.min()) and int(q.max())==8448 for q in g[:2])
    info['synthetic_rows']=len(fixture)
    del fixture,f,g
    # Smaller chunks""")
s=s[:s.index('    # Time the same')]+"""    info['control_exact']=parity.measure(t.ROOT.parent/'net4-width512/fast/run-4/epoch-4.npz')['exact']
    assert info['control_exact']==837
    info['peak_mib']=torch.cuda.max_memory_allocated()/2**20
"""+s[s.index("    assert not opt.state"):]
s=s.replace("    info['timings']=timings\n","")
save('preflight.py',s)
print('Adapted 11-region training and parity tests.')
