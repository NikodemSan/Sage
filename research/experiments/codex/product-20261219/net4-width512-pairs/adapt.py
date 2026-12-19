"""Derive an isolated trainer from the already sealed conventional-512 code."""
import json,hashlib,shutil
from pathlib import Path
R=Path(__file__).resolve().parent
C=R.parent/'net4-width512-pairs-cost'
S=R.parent/'net4-width512'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda p:json.loads(p.read_bytes())
pins={}
def read(rel):
    p=S/rel
    q=(S/'fast' if rel.startswith('fast/') else S)/'ready.json'
    assert load(q)['files'][p.name]==sha(p),p.name
    pins[rel]=sha(p)
    return p
def write(rel,x):
    if rel.endswith('.py'):compile(x,rel,'exec')
    with (R/rel).open('x',encoding='utf8',newline='\n') as f:f.write(x)
def replace(s,a,b,n=1):
    assert s.count(a)==n,(a,s.count(a))
    return s.replace(a,b)
def between(s,a,b,t):
    k=s.index(a)
    return s[:k]+t+s[s.index(b,k+len(a)):]
def sparse(s):
    return between(s,'class Sparse(', 'class Head(', (R/'sparse_extra.py.inc').read_text()+'\n')
def model(s):
    s=replace(s,'self.b2 = nn.Parameter(torch.zeros(OB))','''self.b2 = nn.Parameter(torch.zeros(OB))
        assert kb==8 and hidden==512
        self.pair=nn.Parameter(torch.zeros((1488,256)))''')
    s=between(s,'    def forward(self, first,','    @torch.no_grad()', (R/'extra_model.py.inc').read_text()+'\n')
    s=replace(s,'        self.w1.clamp_', '        self.pair.clamp_(-3.0,3.0)\n        self.w1.clamp_')
    s=between(s,'def load_npz_into(', 'def np_to_t(', '')
    s=replace(s,"    return c\n\n\ndef export_npz", """    c.update(name='sage-k8-h512-local-pairs',inputs=6144+1488,pair_width=256,
             pair_id='6144+index of unordered coloured pawns, sorted by colour then relative square, same or adjacent files, no coincident squares',
             pair_add='both perspectives, channels [0,256), before SCReLU, weights shared across king regions')
    return c


def export_npz""")
    s=replace(s,'w1 = np.zeros((nin + 1, hid), np.int16)','w1 = np.zeros((nin + 1488 + 1, hid), np.int16)')
    s=replace(s,'    w1[nin] = b1','''    w1[nin:-1,:256]=np.clip(np.rint(sd['pair']*QA),-32767,32767)
    w1[-1] = b1''')
    s=between(s,'def acc_bound(w1):','def np_features(','''def acc_bound(w1):
    # Accumulators are int32. Each position has <=32 pieces and <=120 pawn edges.
    assert w1.shape==(7633,512) and not np.any(w1[6144:-1,256:])
    w=w1.astype(np.int64)
    return int((np.abs(w[-1])+32*np.max(abs(w[:6144]),axis=0)+120*np.max(abs(w[6144:-1]),axis=0)).max())


''')
    s=replace(s,'kb = (w1.shape[0] - 1) // 768', '''kb = (w1.shape[0] - 1) // 768
    augmented=w1.shape==(7633,512)
    if augmented:
        import pair_index
        wt=np.concatenate((w1[6144:-1,:256],np.zeros((1,256),np.int16)))
        kb=8; w1=np.concatenate((w1[:6144],w1[-1:]))''')
    s=replace(s,'        a1 = np.clip(a1,', '''        if augmented:
            for index,acc in ((first,a1),(second,a2)):
                ids,_=pair_index.pairs(index)
                acc[:,:256]+=wt[ids].sum(1,dtype=np.int64)
        a1 = np.clip(a1,''')
    return s
def trainer(s):
    s=replace(s,'bound<32767 and z[\'w1\'].shape==(6145,512)',"bound<2**30 and z['w1'].shape==(7633,512)")
    return replace(s,'assert int(np.max(np.abs(w[-1])+32*np.max(abs(w[:-1]),axis=0)))<32767',"""assert bound==nc.acc_bound(w)
        assert np.max(np.abs(w))<=765 and np.any(w[6144:-1,:256])""")
def parity(s):
    return replace(s,'(zb.MAX_PLY+2,2,','(ze.CACHE_BEGIN+ze.CACHE_SIZE//2,2,')
def assess(s):
    s=replace(s,"len(ck['optimizer']['state'])==4","len(ck['optimizer']['state'])==5")
    s=replace(s,'bound<32767','bound<2**30')
    return between(s,"ref=O/'fast/run/epoch-4.npz'","for tag,p in arms.items():","""ref=R.parent/'net4-width512/fast/run-4/epoch-4.npz'
assert t.sha(ref)=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
assert epochs==4
arms={'conventional512':ref,'pair512':path}
""")
def supervisor(s):
    s=replace(s,'Offline width test. Default command is status. Start only after human go-ahead.','Offline pawn-pair trial. Default command is status.')
    return replace(s,"{'epoch4','h256_812m','h512_812m'}","{'conventional512','pair512'}")
def main():
    assert sha(S/'ready.json')=='8d331671b52ca99aaa390ba4c69dd1f33b0bb8a6952354243f3361493154c788'
    assert sha(S/'fast/ready.json')=='ef573956f37fa3c071d1b7acf16be39cab65d5083d587ab444d2475b33cfb01e'
    (R/'fast').mkdir()
    for rel in ('fast/blocks.json','fast/cache.py','fast/worker.py','sl_spec.py','audit.json','test.json','check_data.py','Pause.cmd','Resume.cmd','Status.cmd'):
        shutil.copyfile(read(rel),R/rel)
    for rel,f in [('fast/sparse.py',sparse),('nnue_common.py',model),('assess.py',assess),('train_cuda.py',trainer),('pipeline.py',supervisor),('parity.py',parity)]:
        write(rel,f(read(rel).read_text(encoding='utf8')))
    write('fast/sparse.cu',read('fast/sparse.cu').read_text()+'\n'+(R/'pair.cu').read_text())
    inputs=load(C/'inputs.json')['hashes']
    for src in ['pairs/zboard.py','pairs/zeval.py','oracle.py']:
        assert inputs[src]==sha(C/src)
        shutil.copyfile(C/src,R/Path(src).name)
        pins['../'+C.name+'/'+src]=sha(C/src)
    write('sources.json',json.dumps(pins,indent=1))
if __name__=='__main__':main()
