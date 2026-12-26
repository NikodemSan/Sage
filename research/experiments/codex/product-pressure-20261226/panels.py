"""Pinned child-score pairs. All gaps are second minus first, from the child side."""
from pathlib import Path
import hashlib
import json
import sys
import features as ft
import numpy as np
import chess

R=Path(__file__).resolve().parent
D=R.parent
Q=D/'net4-product-review14'
C=D/'net4-product-contacts'
T=D/'net4-product-transfer'
L=D/'net4-product-leverage'
V=D/'net4-product1024/fast/run-4'
QUALITY='5c3c3a7ff84c60565a1c4316e2728c522953b49a11a74184a62ff23ce28efc93'
NETWORK='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
assert __debug__ and hashlib.sha256((Q/'quality.py').read_bytes()).hexdigest()==QUALITY
sys.path.insert(0,str(Q))
import quality as q
assert q.R==Q
hold,sha,read=q.hold,q.sha,q.read

def output(name,obj):
    path=R/name
    data=(json.dumps(obj,indent=1,sort_keys=True,allow_nan=False)+'\n').encode()
    if not path.exists():
        with path.open('xb') as f:
            f.write(data)
    assert path.read_bytes()==data

def gap(v):
    x=np.asarray(v).reshape(-1,2).astype(np.float64)
    return x[:,1]-x[:,0]

def parent(net,rows):
    with np.load(net,allow_pickle=False) as z:
        return q.compute(rows,z['w1'],z['w2'].reshape(8,-1).astype(np.int64),z['mg'],z['eg'],
                         np.array([0,1,1,2,4,0]*2),np.array([100,320,330,500,900,0]*2),1)

def product():
    return hold(V/'epoch-4.npz',NETWORK)

def previous():
    manifest=read(hold(C/'evidence-sha256.json','e79c0f93bec3cb1f922726a3e146b0880249f405a9ca56c6776f7226a4065d9a'))
    for k in ('fit.npz','result.json','holdout.npz','longer.py'):
        hold(C/k,manifest[k])
    corrected=read(hold(L/'corrected-transfer.json','688182c8cad02f263249b80625e9a727639d8f686fa1b30dc8171b0ce6a830fb'))
    return read(C/'result.json'),corrected

def games():
    manifest=read(hold(T/'evidence-sha256.json','ad7d1132cedcce67a23cadfd1daa226d7289dd0f81247e689d5aa5bb0d00176c'))
    data=hold(T/'scores.npz',manifest['scores.npz'])
    with np.load(data,allow_pickle=False) as z:
        panel={k:z[k] for k in ('rows','id','groups','prices','tags','first_parent','first_placement')}
    assert panel['rows'].shape==(6763,2,36) and panel['prices'].shape==(6763,2)
    assert np.array_equal(panel['rows'][:,0,35],panel['rows'][:,1,35])
    assert len(set(panel['id']))==6763
    assert np.sum(panel['tags'][:,1]*panel['tags'][:,2])==4794
    return panel

def verify_played(panel):
    # Rebuild both children and both price levels, including the colour reversal.
    source=D/'net4-product-decisions/decisions.json'
    records=read(hold(source,'1916f0ba6bca356c9c375dcc4fa7c01bd6198c9781c6f6ea423eaacb90108c9e'))
    groups={k:i for i,k in enumerate(sorted({r['opening'] for r in records}))}
    colours=[0,0]
    cap=lambda x:max(-300,min(300,x))
    for j,i in enumerate(panel['id']):
        z=records[int(i)]
        d=z['decision']
        b=chess.Board(d['fen'])
        assert not z['agreement'] and b.is_valid() and groups[z['opening']]==panel['groups'][j]
        colours[int(not b.turn)]+=1
        quiet=not b.is_check()
        reply=True
        valid=True
        for k,(which,move) in enumerate([('played',d['move']),('alt',z['alt'])]):
            x=b.copy(stack=False)
            m=x.parse_uci(move)
            quiet=quiet and not x.is_capture(m) and not m.promotion
            x.push(m)
            assert x.turn!=b.turn and int(not x.turn)==panel['rows'][j,k,35]
            assert np.array_equal(q.encode(x.fen()),panel['rows'][j,k])
            pv=z['first'][which]['pv']
            assert pv[0]==move
            if len(pv)<2:
                reply=valid=False
            else:
                y=x.parse_uci(pv[1])
                reply=reply and not x.is_capture(y) and not y.promotion
                x.push(y)
                valid=valid and not x.is_check() and x.occupied.bit_count()>=7
        assert panel['tags'][j].tolist()==[b.occupied.bit_count(),int(quiet),int(reply),int(valid),int('second' in z)]
        for k,label in enumerate(('first','second')):
            price=0
            if label in z:
                score=z[label]
                price=cap(cap(score['alt']['cp'])-cap(score['played']['cp']))
            assert panel['prices'][j,k]==price
    assert min(colours)>0
    return colours

def inputs():
    for n in ('PLAN.md','features.py','panels.py','study.py','audit.py'):
        hold(R/n)
    hold(Q/'quality.py',QUALITY)
    rows,z,pc=q.inputs()
    m=read(q.S/'manifest.json')['arrays']['train']
    tr=np.load(hold(q.S/m['path'],m['sha256']),mmap_mode='r')
    src=np.load(hold(q.S/m['source']['path'],m['source']['sha256']),mmap_mode='r')
    assert tr.shape==(1535606,2,36) and tr.dtype==np.int16 and tr.flags.c_contiguous
    assert len(src)==len(tr) and np.array_equal(tr[:,0,35],tr[:,1,35])
    train_frames=set(np.unique(src[:,0]))
    others=set(z['holdout_frame'])
    assert len(train_frames)==240 and len(others)==16 and train_frames.isdisjoint(others)
    # Survey and pilot used different numbering. Compare the original
    # compressed byte intervals rather than their local integer identifiers.
    hashes=read(q.S/'manifest.json')['files']
    pilot=[r['archive'] for r in read(hold(q.S/'sources.json',hashes['sources.json']))]
    survey=read(hold(D/'net4-sibling-labels/sampled.json',
                     '03ad0e2338256a5e6d96afa4fbde69d365cb08de4485901e3293a847cf3066b9'))
    assert survey['archive']==read(hold(q.S/'lock.json',hashes['lock.json']))['plan']['source']
    assert [r['task']['i'] for r in pilot]==list(range(256))
    assert {r['task']['i'] for r in pilot if r['task']['split']=='holdout'}==others
    assert {r['task']['i'] for r in pilot if r['task']['split']=='train'}==train_frames
    assert {r['frame'] for r in survey['frames']}==set(z['sf18_frame'])==set(range(16))
    frames=pilot+[r['info'] for r in survey['frames']]
    spans=sorted((r['start'],r['start']+r['bytes']) for r in frames)
    assert len({r['sha256'] for r in frames})==len(spans)==272
    assert all(lo<hi<=nxt for (lo,hi),(nxt,_) in zip(spans,spans[1:]))
    assert spans[-1][0]<spans[-1][1]<=survey['archive']['size']
    report=hold(V/'verified.json','283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242')
    net=product()
    raw=q.assess('product',report,'product1024',1,net,rows)
    assert np.array_equal(raw,np.r_[z['parent_test'],z['parent_teacher'],z['parent_holdout']])
    assert len(raw)==837+2*(1536+100418)
    historical=games()
    colours=verify_played(historical)
    gr=np.ascontiguousarray(historical['rows'].reshape(-1,36))
    products=parent(net,gr)
    assert np.array_equal(products,historical['first_parent'].reshape(-1))
    former,corrected=previous()
    assert corrected['raw']==sha(T/'scores.npz')
    with np.load(C/'holdout.npz',allow_pickle=False) as prior:
        assert np.array_equal(prior['parent'],gap(raw[837:]))
    return dict(train=tr.reshape(-1,36),ev=rows[837:],start=gap(raw[837:]),pc=pc,labels=z,
                net=net,played=gr,prior=gap(products),games=historical,colours=colours,
                old=former,corrected=corrected)

def panels(a):
    z=a['labels']
    for key,k,span,f in [('archive','archive',slice(1536,None),'holdout_frame'),
            ('500k','sf18_hi',slice(0,1536),'sf18_frame'),('120k','sf18_lo',slice(0,1536),'sf18_frame')]:
        pc=a['pc'][span]
        yield key,'ev',span,gap(z[k]).clip(-300,300),z[f],pc
    hist=a['games']
    pc,quiet,reply,valid,deep=hist['tags'].T
    eligible=pc>=7
    primary=(quiet*reply).astype(bool)
    for key,mask,depth in [('primary',primary,0),('eligible',eligible,0),
                           ('quiet_deep',primary & (deep==1),1)]:
        # Prices for played vs alternative are from the original mover's view.
        # Child evals score the opponent. Negate once, for either root colour.
        yield key,'played',mask,-hist['prices'][mask,depth].astype(float),hist['groups'][mask],pc[mask]
