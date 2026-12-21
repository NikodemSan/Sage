"""Extract, validate, decontaminate and split the anchor positions."""
from paths import *
import chess
import numba
import numpy as np
import subprocess
from collections import Counter
from acquire import plan
from importlib.util import module_from_spec,spec_from_file_location

BANDS=[(21,28,128),(7,20,64),(29,32,32)]
QUALITY='0af58bc621d5a6a55bc6cf37facdd5517784325290c82ba74e5bf3d8b5831988'
EXTERNAL='bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9'
VERIFY='283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242'
PROTECTED={
    'net4-sibling-source/pilot/protected.keys.npy':'5b5b6ecc72fe20ba7e59dab8a0190e02c29fbaf497a2009a09883f0e84afd8d6',
    'net4-sibling-source/pilot/holdout.keys.npy':'d6ba5db3f28d46afd10d51d7c057294e0b3c0c9f972f58e18c0801f0875a87e5',
    'net4-product-pv-source/holdout.keys.npy':'a4d3e6da968b0f58e2ba221c2c8a4ab45ff133fc2d41db35d46163313b002178',
}


def protected():
    groups=[np.load(checked(D/p,h),allow_pickle=False).ravel() for p,h in PROTECTED.items()]
    v=read(checked(OLD/'data/manifest.json',MANIFEST))['validation']
    vr=np.fromfile(checked(OLD/'data'/v['file'],v['sha256']),dtype=binary_format())
    assert len(vr)==262144 and np.isin(vr['key'],groups[0]).all()
    return set(map(int,np.unique(np.concatenate(groups))))


def mix(x):
    x=((x^(x>>30))*0xbf58476d1ce4e5b9)&((1<<64)-1)
    x=((x^(x>>27))*0x94d049bb133111eb)&((1<<64)-1)
    return x^(x>>31)


def rows(rec):
    x=rec['spec']
    base=AREA/x['id']
    a=np.fromfile(checked(base/'accepted.bin',rec['accepted.bin']),dtype=binary_format())
    assert len(a)==rec['counts'][1] and len(a)>0 and a['key'].min()>0
    assert a['pcs'].max()<=768 and a['stm'].max()==1 and a['kings'].max()<=63
    assert a['ply'].min()>=12 and np.max(np.abs(a['score'].astype('i4')))<=3000
    assert a['result'].min()>=-1 and a['result'].max()<=1
    size=np.count_nonzero(a['pcs']!=768,axis=1)
    assert size.min()>=5
    out=[]
    for line in checked(base/'sample.tsv',rec['sample.tsv']).read_text().splitlines():
        i,fen,move,s,y=line.split('\t')
        i=int(i)
        v=a[i]
        b=chess.Board(fen)
        m=chess.Move.from_uci(move)
        assert b.is_valid() and not b.is_check() and b.halfmove_clock<80 and not b.is_game_over()
        assert m in b.legal_moves and not b.is_capture(m) and not m.promotion
        pcs=[(p.piece_type-1+6*int(not p.color))*64+q for q,p in sorted(b.piece_map().items())]
        assert pcs+[768]*(32-len(pcs))==list(v['pcs'])
        assert [b.king(True),b.king(False)]==list(v['kings'])
        assert int(s)==v['score'] and int(y)==v['result'] and int(not b.turn)==v['stm']
        h=mix(1234567+int(not b.turn))
        for p in pcs:
            h^=mix(0x987654321+p)
        assert mix(h)==int(v['key'])
        if i%487==0:
            out.append(dict(frame=x['id'],i=x['i'],arm=x['arm'],index=i,fen=fen,
                            key=mix(h),pieces=len(pcs),black=int(not b.turn),raw=int(s),outcome=int(y)))
    assert [r['index'] for r in out]==list(range(0,len(a),487))
    return out,dict(frame=x['id'],count=len(a),probes=len(out),
                    material_counts=np.bincount(size,minlength=33).tolist(),
                    result_ldw=np.bincount(a['result']+1,minlength=3).tolist())


@numba.njit
def match(xs,table,hits):
    mask=len(table)-1
    for x in xs:
        j=np.int64(x&np.uint64(mask))
        while table[j]:
            if table[j]==x:
                hits[j]=True
                break
            j=(j+1)&mask


def overlap(candidates):
    assert candidates and min(candidates)>0
    mask=(1<<(len(candidates)*4).bit_length())-1
    table=np.zeros(mask+1,'<u8')
    hits=np.zeros(len(table),bool)
    for x in candidates:
        j=x&mask
        while table[j]:
            j=(j+1)&mask
        table[j]=x
    match(table[::-1],table,hits)
    assert np.array_equal(table>0,hits)
    hits[:]=False
    m=read(checked(OLD/'data/manifest.json',MANIFEST))
    shards=[]
    for x in sorted(m['train'],key=lambda v:v['file']):
        p=(OLD/'data'/x['file']).with_suffix('.keys')
        meta=read(p.with_suffix('.json'))
        assert x==meta['rec']
        buf=p.read_bytes()
        assert hashlib.sha256(buf).hexdigest()==meta['keys']
        ks=np.frombuffer(buf,'<u8')
        assert len(ks)==x['count']
        match(ks,table,hits)
        shards.append(dict(file=p.name,keys=meta['keys'],count=len(ks)))
    assert len(shards)==288 and sum(x['count'] for x in shards)==811597824
    put(ROOT/'legacy_keys.json',shards)
    return set(map(int,table[hits]))


def quality():
    p=checked(D/'net4-product-review12/quality.py',QUALITY)
    spec=spec_from_file_location('quality',p)
    q=module_from_spec(spec)
    spec.loader.exec_module(q)
    return q


def product(selected):
    q=quality()
    check=read(checked(MODEL/'test.json',EXTERNAL))
    assert len(check)==837
    encoded=np.array([q.encode(x['fen']) for x in check+selected],np.int16)
    run=MODEL/'fast/run-4'
    scores=q.assess('product',checked(run/'verified.json',VERIFY),'product1024',1,
                    checked(run/'epoch-4.npz',WEIGHTS),encoded)
    for x,s in zip(selected,scores[837:],strict=True):
        x['product']=int(s)


def main():
    pinned_tools()
    samples=read(ROOT/'acquired.json')
    assert [r['spec'] for r in samples]==plan()
    frames=[rows(r) for r in samples]
    keys={x['key'] for rows_,_ in frames for x in rows_}
    put(AREA/'quarantine.json',sorted(keys))
    banned=protected()
    print('distinct anchors',len(keys),'protected union',len(banned),flush=True)
    if (AREA/'collisions.json').exists():
        c=read(AREA/'collisions.json')
        assert c['input']==sha(AREA/'quarantine.json') and c['shards']==sha(ROOT/'legacy_keys.json')
        old=set(c['keys'])
    else:
        old=overlap(keys)
        put(AREA/'collisions.json',dict(input=sha(AREA/'quarantine.json'),
                                         shards=sha(ROOT/'legacy_keys.json'),keys=sorted(old)))
    selected=[]
    seen=set()
    for j,(probes,f) in enumerate(frames):
        ok=[]
        prior=seen.copy()
        for x in probes:
            k=x['key']
            if k not in banned and k not in old and k not in seen and x['pieces']>=7:
                ok.append(x)
            seen.add(k)
        f.update(original=sum(x['key'] in old for x in probes),
                 protected=sum(x['key'] in banned for x in probes),
                 duplicates=len(probes)-len(seen-prior),eligible=len(ok))
        g=np.random.Generator(np.random.PCG64(211226+j))
        for lo,hi,n in BANDS:
            xs=[x for x in ok if lo<=x['pieces']<=hi]
            chosen=[xs[i] for i in g.permutation(len(xs))[:n]]
            f[f'n_{lo}_{hi}']=len(chosen)
            selected.extend(chosen)
    assert len(set(x['key'] for x in selected))==len(selected)
    assert not any(x['key'] in banned or x['key'] in old for x in selected)
    product(selected)
    put(AREA/'panel.json',selected)
    report=dict(protected=PROTECTED,protected_count=len(banned),legacy_count=811597824,
                probes=sum(len(x) for x,_ in frames),distinct=len(keys),
                training_overlap=len(old),protected_overlap=len(banned&keys),
                quarantine=sha(AREA/'quarantine.json'),panel=sha(AREA/'panel.json'),
                selected=len(selected),frames=[f for _,f in frames])
    put(ROOT/'panel_summary.json',report)
    print('selected',len(selected),'training overlap',len(old),'protected overlap',len(banned&keys))


if __name__=='__main__':
    main()
