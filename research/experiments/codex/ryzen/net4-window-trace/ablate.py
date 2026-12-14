from abuild import *
def worker(i,keys):
    z=load_engine(read(P/'cases.json')[keys[0]]['case'].get('arm','pin'),i)
    import zboard as zb
    g=read(W/'raw/causal-g5.json')
    neg=g['arms']['normal']['baseline']['parent']['key']
    mc=next(x['key'] for x in g['second']['a'] if x['index']==157)
    for k in keys:
        raw=read(P/f'raw/{k}.json');orig=raw['original'];direct=k.startswith('t10')
        w=read(W/f'raw/windows-{k}.json')
        path=W/f'state/{k}.npz'
        assert sha(path)==read(W/f'raw/capture-{k}.json')['state']
        with np.load(path,allow_pickle=False) as f:a=[f[str(j)] for j in range(len(f.files))]
        a=[v.item() if not v.shape else v for v in a]
        out={}
        for mode in ['natural','probe']:
            if direct and mode=='probe':continue
            probe=mode=='probe'
            if probe:
                before=read(P/f'raw/child-{k}.json')
                j=before['hits'][0];ctrl=before['arms']['9']
            tests={'base':(0,0),'pvDepth':(1,0),'pvMulti':(2,0),'pvBoth':(3,0)}
            if k=='g5':tests.update(oneDepth=(0,1),oneMulti=(0,2),oneBoth=(0,3))
            results={}
            for name,(pv,single) in tests.items():
                v=[x.copy() if isinstance(x,np.ndarray) and (j0<=19 or j0==23) else x for j0,x in enumerate(a)]
                s=v[9];s[65:]=0;s[12]=0;s[91]=pv;s[92]=single
                if k=='g5':s[95]=neg;s[96]=mc
                if probe:s[69]=1;s[66]=j+1;s[67]=9
                v[10][0]=time.perf_counter()+120
                score=int(z.negamax(*v))
                assert not s[1]
                rows=parse(s)
                rec=dict(move=zb.move_to_uci(int(s[3])) if s[3] else None,score=score,nodes=int(s[0]),accepted=v[7]<score<v[8],start=int(a[9][0]),rows=rows,
                    stats=dict(zip('depthSkip negKey mcKey multiSkip depthAt multiAt multiN multiPV negN negPV unused mcD seBeta beta negD'.split(),map(int,s[94:109]))))
                if name=='base':
                    prior=ctrl if probe else orig
                    assert all(rec[q]==prior[q] for q in ['move','score','nodes'])
                    assert rows==(ctrl['rows'] if probe else raw['trace'][-1]['stages'])
                results[name]=rec
                if probe:rec['triggered']=bool(s[68]);rec['samePrefix']=rows[:j]==ctrl['rows'][:j] and len(rows)>j and all(rows[j][f]==ctrl['rows'][j][f] for f in fields[:14] if f!='after')
                print(k,mode,name,rec['move'],score,rec['nodes'],rec['accepted'],int(s[94]),int(s[97]),int(s[98]),int(s[99]),(rows[j]['score'] if probe and rec['samePrefix'] else '-'),flush=True)
                del v
            out[mode]=results
        write(W/f'raw/ablate-{k}.json',dict(case=k,plan=sha(W/'ablate.json'),tests=out))
        del a
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]),sys.argv[2:])
    else:
        write(W/'ablate.json',dict(script=sha(Path(__file__)),build=sha(W/'abuild.json'),jobs=lanes,design='From saved last aspiration call test neutral depth after failed singular verification, neutral instead of multi-cut, and both, for PV nodes only. Also isolate the first occurrence of either or both specific g5 keys irrespective of PV. Natural root is primary, also diagnostic forced full-PV reply. Count failed aspirations, missed triggers and prefix differences. No retry.'))
        batch(lanes,__file__)

