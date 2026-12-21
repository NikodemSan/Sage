"""Absolute-score continuation. No torch imports or CUDA side effects here."""
from pathlib import Path
import hashlib, json, math, os, sys, time
for name in ('OMP_NUM_THREADS','NUMBA_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
import numpy as np

R=Path(__file__).resolve().parent
W=R.parent
T20=W/'net4-product1024'
OLD=T20/'fast/run-4'
SOURCE=W/'net4-sibling-source/pilot'
LABELS=W/'net4-sibling-labels'
T23=W/'net4-product1024-confirmation/evidence'
sys.path.insert(0,str(W/'net4-product1024-recovery'))
from concluded import complete as completed_schedule
sys.path.pop(0)
OUT=R/'run'
PAUSE=R/'pause.request'
BASE='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
ADAM='61bae954b36dac46b17133fb7816569181127269c62f740a289d554039a1075a'
READY='0cf10700f26691d2b4cf16ab58cf0960f0bec542810cd9f0da9712e712a0d579'
VAL='34dd0396174eb84bc13ee7c53c924cdd50775184ab44cd04b19afcb34a02c406'
PROBES='945695a62928e0531f3ec491fe6a0512f9bdda7f148f0408bfdab804bf64d769'
BATCH,PAIRS,REPLAY,GROUP=16384,4096,8192,1032
SEED=191226
TEMPERATURE=400.
MATERIAL=[100,320,330,500,900,0]*2+[0]
STEPS=198144
if not __debug__: raise RuntimeError('Run without -O so evidence checks are active.')

def read(p):
    return json.loads(Path(p).read_bytes())

def sha(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def atomic(p,record):
    tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf8')
    for _ in range(20):
        try:
            tmp.replace(p)
            return
        except PermissionError:
            time.sleep(.05)
    raise OSError(p.name)

def steps(n):
    assert n>0
    return (n+PAIRS-1)//PAIRS

def lr(j,total):
    assert 0<=j<total
    return 1e-5 + 2e-5*(1+math.cos(math.pi*j/max(1,total-1)))

def check_source_gates():
    # Do these checks before importing torch or reading a large file.
    assert completed_schedule(), 'Wait for verified replay of the 262 originals and 98 supplements'
    primary=read(LABELS/'quality/result.json')
    product=read(LABELS/'product/result.json')
    for report in (primary,product):
        hi,lo=report['hi'],report['lo']
        assert hi['all']['n']==lo['all']['n']==1536
        assert report['passed'] and len(report['gate'])==7 and all(report['gate'].values())
        assert hi['all']['agree']>=.70 and hi['all']['static_gain']>=4.
        assert hi['intervals']['static_gain'][0]>1 and hi['all']['d10_gain']>0
        assert lo['all']['static_gain']>0
        assert all(hi[k]['static_gain']>0 for k in ('white','black','crowded'))
    assert product['both'] and product['hi']['all']['agree']==primary['hi']['all']['agree']
    assert primary['archive']==sha(LABELS/'quality/ok.json')
    assert sha(LABELS/'probes.json')==PROBES
    a=read(LABELS/'product/lock.json')
    assert a['prior']==sha(LABELS/'quality/result.json') and a['rows']==PROBES
    assert a['checks']==primary['archive'] and a['net']['weights.npz']==BASE
    assert sha(LABELS/'RELEVANCE.md')==a['plan']
    assert read(LABELS/'quality/lock.json')['files']['probes.json']==PROBES
    assert sha(T20/'fast/ready.json')==READY
    assert sha(OLD/'verified.json')=='283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242'
    assert sha(OLD/'epoch-4.npz')==BASE and sha(OLD/'resume.pt')==ADAM

    import values
    values.check()

def data(audit=False):
    import values
    return values.data(audit)

def pins():
    import values
    files=[R/f for f in ('recipe.py','rank.py','train.py','verify.py','PLAN.md','selftest.py')]
    files.extend(W/path for path in completed_schedule())
    files.extend([SOURCE/'manifest.json',
                  OLD/'verified.json',T20/'fast/ready.json',LABELS/'probes.json',
                  LABELS/'LABEL-PLAN.md',LABELS/'RELEVANCE.md'])
    files.extend(LABELS/f for f in ('quality/lock.json','quality/ok.json','quality/result.json',
                                   'product/lock.json','product/result.json'))
    files.extend(values.files())
    return dict(objective='absolute deployed Lichess value and original replay',mix=values.SHUFFLE,
                bootstrap=values.BOOT,files={p.relative_to(W).as_posix():sha(p) for p in files},
                parent_model=BASE,parent_adam=ADAM,positions=BATCH,pairs=PAIRS,
                seed=SEED,temperature=TEMPERATURE,python=sys.version,numpy=np.__version__)

def _mix(x):
    x=(x^(x>>30))*np.uint64(0xbf58476d1ce4e5b9)
    x=(x^(x>>27))*np.uint64(0x94d049bb133111eb)
    return x^(x>>31)

# Matches the existing net4-scale812 board+STM key. No castling or EP in the network.
_piece=np.append(_mix(np.arange(768,dtype=np.uint64)+np.uint64(0x987654321)),np.uint64(0))
_side=_mix(np.arange(2,dtype=np.uint64)+np.uint64(1234567))

def board_keys(rows):
    return _mix(_side[rows[:,35]&1]^np.bitwise_xor.reduce(_piece[rows[:,:32]],axis=1))

def contains(sorted_keys,query):
    assert len(sorted_keys)
    return sorted_keys[np.minimum(np.searchsorted(sorted_keys,query),len(sorted_keys)-1)]==query

def material(rows):
    return np.array(MATERIAL,dtype=np.int64)[rows[:,:32]>>6].sum(1)

def deployed(core,rows):
    scaled=core.astype(np.int64)*(208+material(rows)//120)//256
    return np.clip(scaled-scaled*rows[:,33]//212,-20000,20000)

def validate_pairs(rows,keys):
    assert rows.ndim==3 and rows.shape[1:]==(2,36) and rows.dtype==np.int16
    x=rows.reshape(-1,36)
    pieces=x[:,:32]
    assert np.all((0<=pieces)&(pieces<=768))
    assert np.all((pieces[:,1:]>pieces[:,:-1])|(pieces[:,1:]==768))
    assert np.all(np.sum(pieces!=768,axis=1)>=7)
    assert np.all((x[:,35]==0)|(x[:,35]==1)) and np.all(rows[:,0,35]==rows[:,1,35])
    assert np.all((x[:,33]==0)|(x[:,33]==1))
    assert np.all((-300<=x[:,32])&(x[:,32]<=300))
    gap=rows[:,1,32]-rows[:,0,32]
    assert np.all((10<=gap)&(gap<=180))
    assert np.array_equal(rows[:,0,:32]>>6,rows[:,1,:32]>>6)
    for code,k in ((5,x[:,34]&255),(11,x[:,34]>>8)):
        assert np.all((k>=0)&(k<64))
        assert np.all(np.sum(pieces>>6==code,axis=1)==1)
        assert np.all((pieces==(code*64+k)[:,None]).any(1))
    assert np.array_equal(board_keys(x).reshape(-1,2),keys[:,1:])
    assert np.all(keys[:,1]!=keys[:,2])

def array(info,name,dtype,tail):
    assert info['path']==name and info['rows']>0
    path=SOURCE/name
    assert sha(path)==info['sha256'],name
    x=np.load(path,mmap_mode='r',allow_pickle=False)
    assert x.shape==(info['rows'],*tail) and x.dtype==dtype and x.flags.c_contiguous,name
    return x

def quiet_data(audit=False):
    manifest=read(SOURCE/'manifest.json')
    assert manifest['schema']==1 and manifest['complete'] is True
    excl=manifest['exclusions']
    assert excl['validation']['rows']==262144 and excl['validation']['sha256']==VAL
    assert excl['prior']['rows']==811597824
    protect=array(excl['protected'],'protected.keys.npy',np.uint64,())
    assert np.all(protect[1:]>protect[:-1])
    blocked=protect
    sets={}
    for kind in ('holdout','train'):
        entry=manifest['arrays'][kind]
        x=array(entry,kind+'.npy',np.int16,(2,36))
        src=array(entry['source'],kind+'.source.npy',np.uint32,(2,))
        ids=array(entry['keys'],kind+'.keys.npy',np.uint64,(3,))
        assert len(src)==len(ids)==len(x)
        if audit:
            for i in range(0,len(x),16384):
                sl=slice(i,i+16384)
                validate_pairs(x[sl],ids[sl])
                assert not contains(blocked,ids[sl]).any(),kind
        if kind=='holdout':
            blocked=np.unique(np.concatenate([protect,ids.ravel()]))
        sets[kind]=dict(rows=x,src=src,keys=ids)
    assert not np.intersect1d(sets['train']['src'][:,0],sets['holdout']['src'][:,0]).size
    assert len(np.unique(sets['holdout']['src'][:,0]))>=8
    assert steps(len(sets['train']['rows']))<=96*GROUP
    return sets,blocked

def contrast(target,original,trial,frame):
    """Ordered child scores give positive gaps when the first child is preferable."""
    groups,idx=np.unique(frame,return_inverse=True)
    draw=np.random.default_rng(SEED).integers(len(groups),size=(20000,len(groups)))
    sizes=np.bincount(idx)
    denom=sizes[draw].sum(axis=1)
    def cost(p):
        wrong=(1.-np.sign(p))*.5
        return {'regret_cp':np.maximum(target,0)*wrong+np.maximum(-target,0)*(1-wrong),
                'gap_mae':np.abs(target-p),'first_rate':1-wrong}
    before,after=cost(original),cost(trial)
    result=dict(rows=len(frame),frames=len(groups))
    for k in before:
        gain=before[k]-after[k]
        resampled=np.bincount(idx,weights=gain)[draw].sum(axis=1)/denom
        result[k]=dict(parent=float(before[k].mean()),trial=float(after[k].mean()),
                       parent_minus_trial=float(gain.mean()),ci95=np.quantile(resampled,[.025,.975]).tolist())
    return result
