"""Matched Product continuations. Reuse the very same device replay tensor for both arms."""
from trainer import *
import time
import datetime
import msvcrt

STOP=R/'pause.request'
GROUP_SIZE=GROUP*REPLAY


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def digest(array):
    return hashlib.sha256(array).hexdigest()


def atomic(p,obj):
    tmp=p.with_suffix('.new')
    tmp.write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n',
                   encoding='utf8',newline='\n')
    tmp.replace(p)


def inputs():
    pre=read(R/'preflight.json')
    assert pre['parent']==WEIGHTS and pre['adam']==ADAM and pre['exact_zero'] and pre['optimizer_roundtrip']
    for f,h in pre['code'].items():
        checked(R/f,h)
    assert pre['environment']==runtime()
    m=read(checked(OLD/'data/manifest.json',MANIFEST))
    data=read(R/'training.json')
    assert data['selection']==sha(R/'selection.json') and data['scales']==SCALE and data['seed']==SEED
    select=read(R/'selection.json')
    assert select['source']==sha(R/'acquired.json') and select['old']==sha(A/'legacy_keys.json')
    assert select['code']==sha(R/'prepare.py')
    blocked=np.load(checked(AREA/'blocked.npy',select['blocked']),allow_pickle=False)
    assert len(blocked)==select['blocked_count'] and np.all(blocked[1:]>blocked[:-1])
    groups=t.groups(m['train'],5)[:3]
    assert len(set(x['file'] for g in groups for x in g))==9
    recipe=dict(fit=sha(R/'fit.py'),preflight=sha(R/'preflight.json'),data=sha(R/'training.json'),
                parent=WEIGHTS,adam=ADAM,scales=SCALE,seed=SEED,steps=STEPS,batch=REPLAY*2,
                old=[list(x) for x in groups],fresh=data['groups'],blocked=select['blocked'],
                lr_first=lr(0),lr_last=lr(STEPS-1),old_group_epoch=5)
    put(R/'recipe.json',recipe)
    return sha(R/'recipe.json'),recipe,blocked


def order(g,kind):
    gen=torch.Generator(device='cuda').manual_seed(SEED+g*2+kind)
    return torch.randperm(GROUP_SIZE,device='cuda',generator=gen).reshape(GROUP,REPLAY)


def replay(g,recs,blocked):
    entries=read(MODEL/'fast/blocks.json')
    matches={r['file']:r['keys'] for r in read(A/'legacy_keys.json')}
    all_rows=torch.empty((GROUP_SIZE,36),dtype=torch.int16,device='cuda')
    valid=np.ones(GROUP_SIZE,dtype=np.bool_)
    off=0
    for x in recs:
        b=entries[x['file']]
        assert x['sha256']==b['source']
        a=q.cache.read(b)
        assert a.shape==(GROUP_SIZE//3,36) and len(a)==x['count']
        name=Path(x['file']).stem+'.keys'
        keys=np.fromfile(checked(OLD/'data'/name,matches[name]),dtype='<u8')
        assert len(keys)==len(a)
        for j in range(0,len(a),65536):
            sample=a[j:j+65536]
            assert np.array_equal(q.r.board_keys(sample),keys[j:j+len(sample)])
        valid[off:off+len(a)]=~q.r.contains(blocked,keys)
        all_rows[off:off+len(a)].copy_(torch.from_numpy(a.copy()))
        off+=len(a)
        del a
    assert valid.mean()>.99 and off==GROUP_SIZE
    ix=order(g,0)
    fresh=order(g,1)
    report=dict(active=int(valid.sum()),replay=GROUP_SIZE,mask=digest(valid),old_order=digest(ix.cpu().numpy()),
                fresh_order=digest(fresh.cpu().numpy()),records=[x['file'] for x in recs])
    put(R/f'group-{g}.json',report)
    return all_rows,torch.from_numpy(valid).cuda(),ix,fresh


def new_rows(arm,g,rec):
    p=AREA/rec['file']
    assert p==AREA/f'{arm}-g{g}.bin' and rec['count']==GROUP_SIZE
    rows=np.fromfile(p,'<i2').reshape(-1,36)
    assert len(rows)==GROUP_SIZE and digest(rows)==rec['sha256']
    return torch.from_numpy(rows).cuda()


def restore(arm,lock):
    p=AREA/f'{arm}.json'
    if p.exists():
        meta=read(p)
        assert meta['arm']==arm and meta['lock']==lock and meta['slot'] in (0,1)
        path=checked(AREA/f"{arm}-{meta['slot']}.pt",meta['checkpoint'])
        net,opt,info=q.model(path)
        assert info['lock']==lock and info['step']==meta['step'] and info['arm']==arm
    else:
        net,opt,_=q.model()
        info=dict(arm=arm,lock=lock,step=0,start=now(),logs=[])
    return net,opt,info


def save(net,opt,info):
    arm=info['arm']
    p=AREA/f'{arm}.json'
    slot=1-read(p)['slot'] if p.exists() else 0
    target=AREA/f'{arm}-{slot}.pt'
    tmp=target.with_suffix('.partial')
    assert all(torch.isfinite(x).all() for x in net.state_dict().values())
    for state in opt.state.values():
        assert int(state['step'])==PARENT+info['step']
        assert torch.isfinite(state['exp_avg']).all() and torch.isfinite(state['exp_avg_sq']).all()
    torch.save(dict(**info,model=net.state_dict(),optimizer=opt.state_dict()),tmp)
    tmp.replace(target)
    atomic(p,dict(arm=arm,lock=info['lock'],step=info['step'],slot=slot,checkpoint=sha(target)))
    atomic(R/f'{arm}-trace.json',info)


def advance(arm,model,d,pack,g,groups):
    net,opt,info=model
    old,mask,oldix,newix=pack
    start=info['step']-GROUP*g
    if start>=GROUP:
        return True
    assert 0<=start<GROUP and net.qat
    fresh=new_rows(arm,g,groups[arm][g])
    agg=torch.zeros(3,device='cuda',dtype=torch.float64)
    begin=start
    tick=time.perf_counter()
    for i in range(start,GROUP):
        j=g*GROUP+i
        assert info['step']==j
        opt.param_groups[0]['lr']=lr(j)
        opt.zero_grad(set_to_none=True)
        ids=oldix[i]
        batch=torch.cat([fresh[newix[i]],old[ids]])
        v=losses(net,d,batch,mask[ids],arm)
        v[0].backward()
        opt.step()
        net.clip()
        agg+=v.detach()
        info['step']+=1
        if (i+1)%129==0 or (i%16==0 and STOP.exists()):
            av=(agg/(i+1-begin)).tolist()
            assert all(math.isfinite(x) for x in av)
            elapsed=time.perf_counter()-tick
            record=dict(time=now(),loss=av,from_step=GROUP*g+begin,step=j+1,
                        lr=lr(j),fit_seconds=elapsed,positions_per_s=(i+1-begin)*2*REPLAY/elapsed)
            info['logs'].append(record)
            atomic(AREA/'status.json',dict(arm=arm,**record))
            begin=i+1
            agg.zero_()
            tick=time.perf_counter()
            if STOP.exists():
                save(net,opt,info)
                return False
    assert info['step']==(g+1)*GROUP
    save(net,opt,info)
    print('saved',arm,info['step'],now(),flush=True)
    return True


def run(mode):
    assert mode in ('start','resume')
    if mode=='start':
        assert not (R/'recipe.json').exists() and not any((AREA/f'{a}.json').exists() for a in ARMS)
    assert not STOP.exists() and not (R/'completed.json').exists()
    lock,recipe,blocked=inputs()
    models={a:restore(a,lock) for a in ARMS}
    d=q.sparse.FastInputs(t)
    print('inputs verified',lock,now(),flush=True)
    for g in range(3):
        if all(v[2]['step']>=(g+1)*GROUP for v in models.values()):
            continue
        pack=replay(g,recipe['old'][g],blocked)
        for arm in ARMS:
            if STOP.exists() or not advance(arm,models[arm],d,pack,g,recipe['fresh']):
                print('paused at saved boundary',flush=True)
                return
        del pack
    valid=q.validation()
    report={}
    for arm,(net,opt,info) in models.items():
        assert info['step']==STEPS and info['logs'][-1]['step']==STEPS
        loss=t.validate(net,d,valid)
        reloaded,_,meta=restore(arm,lock)
        assert meta==info
        with tempfile.TemporaryDirectory(dir=AREA) as sub:
            p=Path(sub)/'check.npz'
            x=export(reloaded,p,arm,STEPS,lock)
            dest=R/f'{arm}.npz'
            if dest.exists():
                assert sha(dest)==x['sha256']
            else:
                assert export(net,dest,arm,STEPS,lock)==x
            q.same_weights(dest,p)
        report[arm]=dict(export=x,validation=loss,checkpoint=read(AREA/f'{arm}.json')['checkpoint'],
                         trace=sha(R/f'{arm}-trace.json'),step=STEPS)
    put(R/'completed.json',dict(lock=lock,finished=now(),arms=report,
                                replay=sum(read(R/f'group-{i}.json')['active'] for i in range(3))))
    print('complete',report,flush=True)


if __name__=='__main__':
    with (AREA/'fit.lock').open('a+b') as f:
        f.seek(0)
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        run(sys.argv[1])
