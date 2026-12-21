"""Use the exact integer contract to assess final and starting exports on identical rows."""
from pathlib import Path
import json, sys, subprocess, hashlib, tempfile, time
import chess, numpy as np
import recipe as r
from rank import torch,t,same_weights,export

def encode(fen):
    b=chess.Board(fen)
    pieces=sorted((p.piece_type-1+6*int(not p.color))*64+s for s,p in b.piece_map().items())
    assert 7<=len(pieces)<=32 and b.is_valid() and not b.is_check()
    return pieces+[768]*(32-len(pieces))+[0,b.halfmove_clock,b.king(True)|(b.king(False)<<8),int(not b.turn)]

def np_oracle(z,x):
    kings=np.stack((x[:,34]&255,x[:,34]>>8),1)
    return r.deployed(t.nc.np_eval(z,x[:,:32],x[:,35],kings),x)

class Integer:
    """Batched exact int32 sums, int64 head and floor divisions. No float rounding."""
    def __init__(self,path):
        with np.load(path,allow_pickle=False) as z: self.z=dict(z)
        w=torch.from_numpy(self.z['w1']).cuda()
        self.bias=w[-1].clone()
        w[-1].zero_()                  # In the file the pad row stores the bias.
        self.w=w
        self.head=torch.from_numpy(self.z['w2'].reshape(8,1025)).cuda().long()
        self.inputs=t.Inputs()
        self.values=torch.tensor(r.MATERIAL,dtype=torch.int32,device='cuda')

    @torch.no_grad()
    def score(self,rows):
        # Avoid the peak memory cost of gathering an entire dense 16k row batch.
        parts=[]
        for i in range(0,len(rows),1024):
            p=torch.from_numpy(rows[i:i+1024].copy()).cuda()
            first,second,base,kind,_,_=self.inputs.unpack(torch.nn.functional.pad(p,(4,0)))
            def terms(f):
                x=(self.w[f].sum(1,dtype=torch.int32)+self.bias).clamp_(0,255)
                return x[:,:512]*x[:,512:]
            products=torch.cat((terms(first),terms(second)),1)
            head=self.head[kind]
            acc=(products*head[:,:1024]).sum(1)+head[:,1024]*255*255
            core=base.long()+(acc*400)//(255*255*4096)
            mat=self.values[p[:,:32].long()>>6].sum(1)
            value=core*(208+mat//120)//256
            parts.append((value-value*p[:,33]//212).clamp(-20000,20000))
        a=torch.cat(parts).cpu().numpy()
        subset=rows[:min(len(rows),128)]
        assert np.array_equal(a[:len(subset)],np_oracle(self.z,subset))
        return a

def teacher():
    # Only score the frozen source-quality set. No model decisions select samples.
    original=r.read(r.LABELS/'quality/ok.json')
    products=r.read(r.LABELS/'product/result.json')
    lines={}
    for name,digest in products['files'].items():
        path=r.LABELS/'product'/name
        assert path.name==name and r.sha(path)==digest
        lane=r.read(path)
        assert lane['net']==r.BASE
        for row in lane['rows']:
            assert row['i'] not in lines
            lines[row['i']]=row
    assert len(lines)==1536
    rows,hi,lo,frames,base=[],[],[],[],[]
    for i,s in enumerate(r.read(r.LABELS/'probes.json')):
        path=r.LABELS/'quality'/f'{i:04d}.json'
        assert r.sha(path)==original[path.name]
        f=r.read(path)
        assert f['input']==s and s['i']==i
        line=lines[i]
        assert line['fen']==s['fen']
        for j,child in enumerate(s['child']):
            rows.append(encode(child[0]))
            record=f['result'][j]
            hi.append(record['hi']['cp'])
            lo.append(record['lo']['cp'])
            base.append(line['children'][j]['stm'])
        frames.append(s['frame'])
    return tuple(np.asarray(k,dtype=d) for k,d in ((rows,np.int16),(hi,np.int32),
                 (lo,np.int32),(frames,np.int32),(base,np.int32)))

def gaps(x):
    return x[1::2]-x[0::2]

def compare(sets,trial,validation):
    import parity,values
    assert Path(parity.__file__)==r.T20/'parity.py'
    ref=r.OLD/'epoch-4.npz'
    hold=sets['holdout']
    frame=hold['frame'];cut=hold['quiet']
    rows=hold['rows'].reshape(-1,36)
    test=np.array([encode(x['fen']) for x in r.read(r.T20/'test.json')],np.int16)
    witness=r.read(r.OLD/'verified.json')['scores']['product1024']
    assert witness['sha256']==r.BASE and witness['exact']==837
    quiet,hi,lo,eframe,played=teacher()
    Q=values.Q
    quality=dict(np.load(Q/'scores.npz',allow_pickle=False))
    probe=r.read(Q/'probe.json')
    more=np.array([encode(t['fen']) for b in probe for t in b['lines']],np.int16)
    assert len(more)==len(quiet)==3072
    assert np.array_equal(np.concatenate((test,more)),quality['rows'])
    survey=np.concatenate((quiet,more))
    sframe=np.concatenate((eframe,np.array([r['frame'] for r in probe])))
    assert np.all(np.bincount(sframe)==192)
    stored=dict(holdout_frame=frame,archive=rows[:,32],
        sf18_hi=np.concatenate((hi,quality['sf'][:,:,2].ravel())),
        sf18_lo=np.concatenate((lo,quality['sf'][:,:,1].ravel())),sf18_frame=sframe)
    engine={}
    prior=dict(np.load(r.W/'net4-sibling-train/run/comparison.npz',allow_pickle=False))
    for name,weights in [('parent',ref),('trial',trial)]:
        integer=Integer(weights)
        observed=integer.score(test)
        engine[name]=parity.measure(weights,r.T20/'test.json')
        assert engine[name]['exact']==837 and engine[name]['sha256']==r.sha(weights)
        assert abs(np.mean(np.abs(observed-np.array([x['cp'] for x in r.read(r.T20/'test.json')])))
                   -engine[name]['mae'])<1e-9
        assert np.array_equal(observed,np_oracle(integer.z,test))
        stored[name+'_test']=observed
        stored[name+'_teacher']=integer.score(survey)
        stored[name+'_holdout']=integer.score(rows)
        for each,target in [(survey,stored[name+'_teacher']),(rows,stored[name+'_holdout'])]:
            ids=np.linspace(0,len(each)-1,256,dtype=int)
            assert np.array_equal(target[ids],np_oracle(integer.z,each[ids]))
        if name=='parent':
            assert np.array_equal(observed,witness['per_row'])
            assert np.array_equal(stored['parent_teacher'],np.concatenate((played,quality['reference'].ravel())))
            assert np.array_equal(stored['parent_holdout'][:2*cut],prior['parent_holdout'])
        del integer
    assert cut==100418 and len(frame)==123294
    target=stored['archive'].astype(np.int64)
    gap=target[::2]-target[1::2]
    assert ((gap[:cut]<=-10)&(gap[:cut]>=-180)).all() and ((gap[cut:]>=10)&(gap[cut:]<=180)).all()
    summary=dict(engine=engine,validation=validation,archive=values.panels(target,
          stored['parent_holdout'],stored['trial_holdout'],frame,cut))
    assert abs(summary['archive']['quiet']['cost']['parent']-11.611)<.001
    for name,tgt in [('sf18_500k',stored['sf18_hi']),('sf18_120k',stored['sf18_lo'])]:
        summary[name]=values.panels(tgt,stored['parent_teacher'],stored['trial_teacher'],sframe,1536,True)
    assert abs(summary['sf18_500k']['quiet']['mae']['parent']-49.819010416666664)<1e-10
    assert abs(summary['sf18_500k']['continuations']['mae']['parent']-48.4560546875)<1e-10
    tmp=r.OUT/'comparison.partial.npz'
    np.savez(tmp,**stored)
    tmp.replace(r.OUT/'comparison.npz')
    delta=r.OUT/'incremental.partial.json'
    subprocess.run([sys.executable,'-B',str(r.T20/'deltas.py'),str(trial),str(delta)],
                   check=True,cwd=r.OUT)
    info=r.read(delta)
    assert info['weights']==r.sha(trial) and info['compared']['legal']==23859 and info['direct']['queries']==25541
    delta.replace(r.OUT/'incremental.json')
    gate=values.gates(summary['archive'],summary['sf18_500k'],validation,engine)
    return dict(**summary,gate=gate,warrants_games=all(gate.values()))

def final(sets,net,metadata,inputs,valid):
    # Export only the final checkpoint. A resumed audit recomputes every metric.
    key=metadata['lock']
    path=r.OUT/'candidate.npz'
    with tempfile.TemporaryDirectory(dir=r.OUT) as d:
        test=Path(d)/'export.npz'
        result=export(net,test,metadata['step'],key)
        if path.exists():
            same_weights(path,test)
            assert r.sha(test)==r.sha(path)
        else:
            test.replace(path)
    validation=dict(parent=r.read(r.OLD/'verified.json')['history'][-1],trial=t.validate(net,inputs,valid))
    assert np.isfinite(validation['trial'])
    summary=compare(sets,path,validation)
    summary.update(fit=metadata,export=result,pins=r.pins(),checksums={f:r.sha(r.OUT/f) for f in
                   ('candidate.npz','comparison.npz','incremental.json','resume.pt')})
    r.atomic(r.OUT/'result.json',summary)
    return summary
