"""One local, explicitly invoked absolute-score pilot. Never starts a match or downloads data."""
import sys,os,json,time,math,traceback,tempfile
from pathlib import Path
import recipe as r

def report(stage,**values):
    obj=dict(stage=stage,utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),pid=os.getpid(),**values)
    r.atomic(r.R/'status.json',obj)
    with (r.R/'events.jsonl').open('a',encoding='utf8') as output:
        output.write(json.dumps(obj,allow_nan=False)+'\n')
    print(json.dumps(obj,allow_nan=False),flush=True)

def preflight(sets,excluded,env):
    import rank as q
    from verify import Integer
    then=time.monotonic()
    torch=q.torch
    net,opt,state=q.model()
    mixed=q.Mixed()
    valid=q.validation()
    reference=r.read(r.OLD/'verified.json')['history'][-1]
    observed=q.t.validate(net,mixed.fast,valid)
    assert observed==reference,(observed,reference)
    del valid
    torch.cuda.reset_peak_memory_stats()
    with tempfile.TemporaryDirectory(dir=r.R) as d:
        path=Path(d)/'zero.npz'
        q.export(net,path,0,'preflight')
        q.same_weights(path,r.OLD/'epoch-4.npz')
        probe=sets['train']['rows'][:128].reshape(-1,36)
        Integer(path).score(probe)
    replay=q.replay(0,excluded)
    pairs=sets['train']['rows']
    assert len(pairs)>=r.PAIRS
    x,mask=q.batch(q.chunk(pairs,0,1)[0],replay,0)
    records=[q.dense_parity(net,mixed,x,mask,r.PAIRS)]
    # Deliberately exercise both masking paths, even on a whole-batch dataset.
    mask[::37]=False
    x[2*113:r.REPLAY]=x[0].clone()
    records.append(q.dense_parity(net,mixed,x,mask,113))
    assert all(int(s['step'])==r.STEPS for s in opt.state.values())
    assert all(p.grad is None for p in net.parameters())
    del x,mask,replay
    torch.cuda.empty_cache()
    # Re-load the exact T20 optimizer and checkpoint before committing the preflight.
    with tempfile.TemporaryDirectory(dir=r.R) as d:
        temp=Path(d)/'restore.pt'
        torch.save(dict(model=net.state_dict(),optimizer=opt.state_dict(),step=0,lock='fixture'),temp)
        other,other_opt,meta=q.model(temp)
        assert meta==dict(step=0,lock='fixture')
        for p,o in zip(net.parameters(),other.parameters(),strict=True):
            assert torch.equal(p,o)
            assert all(torch.equal(v,other_opt.state[o][k]) for k,v in opt.state[p].items())
        assert opt.state_dict()['param_groups']==other_opt.state_dict()['param_groups']
    return dict(inputs=r.pins(),environment=env,train_pairs=len(pairs),
                holdout_pairs=len(sets['holdout']['rows']),updates=0,
                actual_steps=r.steps(len(pairs)),anchor_loss=observed,zero_export=True,
                roundtrip=True,parity=records,peak_mib=torch.cuda.max_memory_allocated()/2**20,
                seconds=time.monotonic()-then)

def save(net,opt,metadata):
    from rank import torch
    pointer=r.OUT/'progress.json'
    if metadata['step']==metadata['total']:
        slot='resume.pt'
    else:
        prior=r.read(pointer)['file'] if pointer.exists() else ''
        slot='slot-1.pt' if prior=='slot-0.pt' else 'slot-0.pt'
    path=r.OUT/slot
    tmp=r.OUT/'checkpoint.tmp'
    torch.save(dict(**metadata,model=net.state_dict(),optimizer=opt.state_dict()),tmp)
    tmp.replace(path)
    r.atomic(pointer,dict(file=slot,sha256=r.sha(path),step=metadata['step'],lock=metadata['lock']))

def restore(key,total):
    import rank as q
    p=r.read(r.OUT/'progress.json')
    assert p['lock']==key and 0<=p['step']<=total
    assert p['file'] in ('slot-0.pt','slot-1.pt','resume.pt')
    path=r.OUT/p['file']
    assert r.sha(path)==p['sha256']
    net,opt,meta=q.model(path)
    assert meta['step']==p['step'] and meta['lock']==key and meta['total']==total
    return net,opt,meta

def fit(sets,excluded,key,resume):
    import rank as q
    torch=q.torch
    pairs=sets['train']['rows']
    total=r.steps(len(pairs))
    if resume and (r.OUT/'progress.json').exists():
        net,opt,meta=restore(key,total)
    else:
        net,opt,_=q.model()
        meta=dict(step=0,total=total,lock=key,pairs=0,used_replay=0,
                  sums=[0.,0.,0.],epoch=1,mode='QAT',initial_step=r.STEPS)
        save(net,opt,meta)
    start=meta['step']
    report('loaded',step=start,total=total)
    if r.PAUSE.exists():
        report('paused',step=start,total=total)
        return False
    mixed=q.Mixed()
    totals=torch.tensor([*meta['sums'],meta['used_replay']],dtype=torch.float64,device='cuda')
    begin=time.monotonic()
    for g in range(start//r.GROUP,(total+r.GROUP-1)//r.GROUP):
        left,right=g*r.GROUP,min(total,(g+1)*r.GROUP)
        if max(left,start)==right: continue
        replay=q.replay(g,excluded)
        siblings=q.chunk(pairs,left,right)
        for j in range(max(left,start),right):
            if r.PAUSE.exists():
                meta.update(step=j,pairs=min(j*r.PAIRS,len(pairs)),sums=totals[:3].tolist(),used_replay=int(totals[3]))
                assert all(math.isfinite(v) for v in meta['sums'])
                save(net,opt,meta)
                report('paused',step=j,total=total)
                return False
            idx=j-left
            packed,mask=q.batch(siblings[idx],replay,idx)
            n=min(r.PAIRS,len(pairs)-j*r.PAIRS)
            opt.param_groups[0]['lr']=r.lr(j,total)
            opt.zero_grad(set_to_none=True)
            loss=mixed.evaluate(net,packed,mask,n)
            loss[0].backward()
            opt.step()
            net.clip()
            totals[:3].add_(loss.detach())
            totals[3].add_(mask.sum())
            k=j+1
            if k==start+1 or k%64==0 or k==right:
                sums=totals.tolist()
                assert all(math.isfinite(v) for v in sums) and math.isfinite(loss[0].item())
                meta.update(step=k,pairs=min(k*r.PAIRS,len(pairs)),sums=sums[:3],used_replay=int(sums[3]))
                secs=time.monotonic()-begin
                report('training',step=k,total=total,pairs=meta['pairs'],used_replay=meta['used_replay'],
                       lr=opt.param_groups[0]['lr'],loss=loss.tolist(),seconds_left=(total-k)*secs/(k-start))
                if k%256==0 or k==right: save(net,opt,meta)
        del replay,siblings
    assert meta['step']==meta['total'] and meta['pairs']==len(pairs)
    assert .99*total*r.REPLAY<=meta['used_replay']<=total*r.REPLAY
    if r.PAUSE.exists():
        report('paused',step=total,total=total)
        return False
    return True

def execute(mode):
    import rank as q
    env=q.runtime()
    if mode=='check':
        report('checking',environment=env)
        sets,excluded=r.data(audit=True)
        result=preflight(sets,excluded,env)
        assert result['actual_steps']==465 and result['peak_mib']<4096
        r.atomic(r.R/'preflight.json',result)
        report('ready',pairs=result['train_pairs'],steps=result['actual_steps'],updates=0,
               preflight=r.sha(r.R/'preflight.json'))
        return
    seal=r.R/'preflight.json'
    old=r.read(seal)
    assert old['inputs']==r.pins() and old['environment']==env
    assert old['updates']==0 and old['zero_export'] and old['roundtrip']
    key=r.sha(seal)
    report('loading',mode=mode,lock=key)
    sets,excluded=r.data()
    assert len(sets['train']['rows'])==old['train_pairs']
    assert len(sets['holdout']['rows'])==old['holdout_pairs']
    if mode=='start':
        r.OUT.mkdir()
        r.atomic(r.OUT/'recipe.json',dict(lock=key,inputs=old['inputs']))
    else:
        assert r.read(r.OUT/'recipe.json')==dict(lock=key,inputs=old['inputs'])
    if not fit(sets,excluded,key,mode=='resume'): return
    report('verifying',steps=old['actual_steps'])
    q.torch.cuda.empty_cache()
    import verify
    net,opt,meta=restore(key,old['actual_steps'])
    assert meta['step']==meta['total'] and meta['pairs']==old['train_pairs']
    assert r.pins()==old['inputs']
    final=verify.final(sets,net,meta,q.sparse.FastInputs(q.t),q.validation())
    report('complete',weights=final['export']['weights'],gate=final['gate'],steps=meta['step'],
           warrants_games=final['warrants_games'],result=r.sha(r.OUT/'result.json'))

def main(mode):
    if mode=='status':
        print(r.read(r.R/'status.json') if (r.R/'status.json').exists() else 'Not started')
        return
    if mode=='pause':
        r.PAUSE.touch(exist_ok=True)
        print('Pause requested. Watch status for confirmation after the next batch or load.')
        return
    if mode not in ('check','start','resume'): raise SystemExit('Use check, start, pause, resume or status')
    r.check_source_gates()
    import msvcrt
    with (r.R/'worker.lock').open('a+b') as handle:
        msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        if mode=='check':
            assert not r.OUT.exists() and not (r.R/'preflight.json').exists()
        elif mode=='start':
            assert not r.OUT.exists(), 'Existing pilot. Use resume.'
        else:
            assert (r.OUT/'recipe.json').is_file() and not (r.OUT/'result.json').exists()
            r.PAUSE.unlink(missing_ok=True)
        try:
            execute(mode)
        except BaseException as e:
            report('failed',mode=mode,error=type(e).__name__)
            with (r.R/'errors.log').open('a',encoding='utf8') as f: traceback.print_exc(file=f)
            raise

if __name__=='__main__':
    if len(sys.argv)!=2: raise SystemExit('Use check, start, pause, resume or status')
    main(sys.argv[1])
