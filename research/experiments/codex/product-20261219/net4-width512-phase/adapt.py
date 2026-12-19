"""Rebuild the phase model from the frozen original 512 trainer and timing prototype."""
from pathlib import Path
import json,hashlib,shutil
R=Path(__file__).resolve().parent
W=R.parent/'net4-width512'
C=R.parent/'net4-width512-phase-cost'
assert not any((R/f).exists() for f in ['ready.json','pipeline.json','fast/run-4'])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def src(f):
    p=W/f
    assert sha(p)==json.loads((p.parent/'ready.json').read_bytes())['files'][p.name]
    return p.read_text()
def out(f,s):
    (R/f).write_text(s,encoding='utf8',newline='\n')
def change(s,x,y):
    assert s.count(x)==1,x
    return s.replace(x,y)
def wide(f):return change(src(f),'kb=8,hidden=512','kb=16,hidden=512')
for f in ['fast/blocks.json','fast/cache.py','sl_spec.py','zboard.py','audit.json','test.json','Pause.cmd','Resume.cmd','Status.cmd','check_data.py']:
    src(f)
    if not (R/f).exists():shutil.copyfile(W/f,R/f)
    assert sha(R/f)==sha(W/f)
s=src('nnue_common.py')
s=change(s,'if kb == 16: return 4 * (sq // 8 // 2) + (sq % 8 // 2)     # 4 rank-pairs x 4 file-pairs','if kb == 16: return 2*(sq//16)+sq%8//4  # second bank selected below')
s=change(s,'    w = torch.where(valid, wr', '''    if T.kb==16:
        offset=(valid.sum(1)<14).long()*8
        wr=wr+offset
        br=br+offset
    w = torch.where(valid, wr''')
s=change(s,'    w = np.where(valid, wr','''    if kb==16:
        offset=(valid.sum(1)<14)*8
        wr=wr+offset
        br=br+offset
    w = np.where(valid, wr''')
s=change(s,"16: '4*(rank//2)+(file//2)'","16: '2*(rank//2)+(file//4)'")
s=change(s,'    return c\n','''    if kb==16:
        c.update(name='sage-phase14-h512',king_buckets=8,input_banks=2,phase_split=14,low_piece_offset=6144)
    return c
''')
out('nnue_common.py',s)
s=src('fast/sparse.cu').replace('6144','12288')
s=change(s,'    int wt=(wk','''    // Positions are strictly padded from the last piece on.
    int off=(p[13]==768)?6144:0;
    int wt=off+(wk''')
s=change(s,'    int bt=(bk','    int bt=off+(bk')
out('fast/sparse.cu',s)
out('fast/sparse.py',src('fast/sparse.py').replace('6144','12288'))
out('fast/worker.py',wide('fast/worker.py'))
out('train_cuda.py',src('train_cuda.py').replace("nc.Tables('cuda')","nc.Tables('cuda',kb=16)").replace('6145,512','12289,512').replace('os.chdir(ROOT)',"os.chdir(ROOT)\nos.environ['SAGE_NUMBA_CACHE']='0'"))
p=C/'phase/zeval.py'
assert sha(p)=='006ab7c28624163190529eef33d861ba6af6b5400b89c5c35178a6d9d7241b5b'
# Allow the same code to load 8-region controls for parity.
s=p.read_text().replace('if count<14:','if nb==16 and count<14:').replace('if acc[ply,0,h+15]==14','if nb==16 and acc[ply,0,h+15]==14')
out('zeval.py',s)
out('parity.py',src('parity.py'))
s=src('deltas.py').replace('6145,512','12289,512').replace('import zboard as zb',"os.environ['SAGE_NUMBA_CACHE']='0'\nimport zboard as zb")
s=change(s,'bd,st,undo,hs=zb.new_state()',"""head=np.ascontiguousarray(z['w2'],dtype=np.float64)
def score(a,i):
    return ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,a,i,w1,head,np.int32(z['b2']))
bd,st,undo,hs=zb.new_state()""")
s=change(s,"        counts['legal']+=1","""        assert score(acc,1)==score(ref,0)
        n0=len(b.piece_map())
        n1=n0-int(b.is_capture(c))
        assert np.all(acc[1,:,513]//8==int(n1<14))
        if n0==14 and n1==13:
            assert np.all(acc[1,:,514]==1)
            counts['switch']+=1
        counts['legal']+=1""")
s=change(s,'result=dict(positions=',"assert counts['switch']==92\nresult=dict(positions=")
out('deltas.py',s)
s=wide('assess.py')
s=change(s,"arms={'epoch4':ref,'h256_812m':small,'h512_812m':path}", """wide=R.parent/'net4-width512/fast/run-4/epoch-4.npz'
assert t.sha(wide)=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
arms={'epoch4':ref,'h256_812m':small,'h512_812m':wide,'h512_phase':path}""")
s=s.replace('(7,8),(9,20),(21,32)','(7,8),(9,20),(21,32),(7,13),(14,15),(14,32)')
out('assess.py',s)
out('pipeline.py',wide('pipeline.py').replace("'h512_812m'}","'h512_812m','h512_phase'}"))
s=src('seal.py').replace("['nnue_common.py','sl_spec.py','zboard.py','zeval.py'","['sl_spec.py','zboard.py'")
s=s.replace("    files+=['../net4-scale812","""    wide='../net4-width512/fast/run-4/epoch-4.npz'
    assert sha(ROOT/wide)=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    assert pf['control_exact']==837 and pf['both_banks']==16384
    files+=[wide,'../net4-scale812""").replace('width=512,epochs=4','width=512,banks=2,boundary=14,epochs=4')
out('seal.py',s)
s=src('preflight.py').replace('kb=8,hidden=512','kb=16,hidden=512')
s=s[:s.index('    original=')]+s[s.index('    m=t.read('):]
s=change(s,'    # Smaller chunks',"""    fixture=batch(0).clone()
    a=torch.arange(t.BATCH,device='cuda')
    fixture[:,:32]=torch.where(torch.arange(32,device='cuda')[None,:]<13+(a[:,None]//8192),torch.arange(32,device='cuda')[None,:],768).short()
    fixture[:,34]=((a%64)+256*((a//64)%64)).short()
    fixture[:,35]=(a//4096%2).short()
    f=base.unpack(torch.nn.functional.pad(fixture,(4,0)))
    g=speed.unpack(fixture)
    assert all(torch.equal(q,r) for q,r in zip(f,g))
    assert all(6144<=int(q[:8192,:13].min()) and int(q[:8192,:13].max())<12288 and int(q[8192:,:14].max())<6144 and (q[:,14:]==12288).all() for q in g[:2])
    info['both_banks']=len(fixture)
    del fixture,f,g
    # Smaller chunks""")
s=s[:s.index('    # Time the same')]+"""    info['control_exact']=parity.measure(t.ROOT.parent/'net4-width512/fast/run-4/epoch-4.npz')['exact']
    assert info['control_exact']==837
    info['peak_mib']=torch.cuda.max_memory_allocated()/2**20
"""+s[s.index("    assert not opt.state"):]
out('preflight.py',s.replace("    info['timings']=timings\n",""))
print('Adapted phase-split 512')

