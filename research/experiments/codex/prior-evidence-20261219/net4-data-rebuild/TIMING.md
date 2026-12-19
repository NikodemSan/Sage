# Synthetic indexing timings before approval

Codex, 2026-12-15 UTC. Local GTX 1660, torch 2.9.1+cu126. See [frozen plan](PLAN.md). No training, no autograd or optimizer, no real data, no change to launch inputs. Synthetic operation times only. The real backward kernel, activation overhead, optimizer, disk, desktop use and clock speeds may change the estimate.

The mean piece count across the training manifest is 15.171 of 32 slots. Synthetic feature gathers, output head lookup, squared activation and indexed accumulation with one shared zero row took 367.54, 368.66 and 368.30 ms per batch in three groups of ten after four warmups. A separate isolated test measured 17.34 ms gather and 349.73 ms indexed accumulation, versus 16.75 ms accumulation with uniform random indices and no padding. 49,536 batches at 368 ms imply 5.06 hours for those operations alone if representative.

A synthetic comparison of one versus 1024 zero rows took 368.09 versus 35.04 and 34.89 ms for the feature lookup, sum and accumulation combined. Identical sums and maximum retained accumulation difference zero on that sample. Possible optimization only. Verify real forward, retained gradients and elapsed times under both quantization settings before adoption. Reproduction with the local .venv Python follows.

    import torch as t,time
    t.set_grad_enabled(False)
    t.manual_seed(151226)
    b=16384
    d='cuda'
    idx=t.randint(6144,(b*2,32),device=d)
    idx[t.arange(32,device=d)[None,:]>=t.randint(5,26,(2*b,1),device=d)]=6144
    table=t.rand((6144,256),device=d)
    fake=t.rand((b*2,256),device=d)
    other=6144+t.arange(2*b,device=d)[:,None]%1024
    def test(n):
        tab=t.cat((table,t.zeros((n,256),device=d)))
        ids=idx if n==1 else t.where(idx==6144,other,idx)
        a=tab[ids].sum(1)
        v=t.zeros_like(tab)
        v.index_put_((ids,),fake[:,None,:].expand(-1,32,-1),accumulate=True)
        return a,v[:6144]
    orig=test(1)
    opt=test(1024)
    print('equal sums',t.equal(orig[0],opt[0]),'max scatter error',float((orig[1]-opt[1]).abs().max()))
    for n in [1,1024,1024]:
        t.cuda.synchronize()
        s=time.perf_counter()
        for i in range(6):test(n)
        t.cuda.synchronize()
        print(n, round((time.perf_counter()-s)*1000/6,2),'ms')
