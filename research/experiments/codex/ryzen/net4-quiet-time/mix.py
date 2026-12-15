"""Factorial attribution of inherited tables at each of the seven selected roots."""
from cross import *
import itertools, hashlib
groups=[['tt'],['history','cont','caphist','counter'],['corr']]
def freeze():
    tasks=read('cross-plan.json')['tasks']
    write('mix-plan.json',dict(tasks=tasks,script=sha(Path(__file__)),prior=sha(ROOT/'cross-plan.json'),groups=groups,
        inputs={str(t['index']):sha(ROOT/f"raw/cross-{t['index']}.json") for t in tasks},
        design='Diagnostic hybrids only. Independently take the prior TT, ordering bundle and correction history from either D8 prime, then use either LMP rule. Common depth and one extra. Reproduce all four pure-state runs per root exactly.'))
def worker(lane):
    pin(lane)
    p=read('mix-plan.json')
    assert p['script']==sha(Path(__file__)) and p['prior']==sha(ROOT/'cross-plan.json')
    engine,_=start_engine('trace')
    import zsearch as zs
    cases=read('timed-cases.json')
    for job in p['tasks'][lane::6]:
        i=job['index'];d=job['depth'];c=cases[i]
        rows=[];sources={};hashes={};meta={}
        for arm in [0,4]:
            engine.new_game();engine.sinfo[:]=0;engine.last_move=0
            for k,fen in enumerate(c['prefix']):
                if fen.split()[1]==c['fen'].split()[1] and len(c['prefix'])-k<=6:
                    engine.search(fen,60000,60000,max_depth=8,allow_rescue=False,watch=(0,0,arm,0))
                    assert not engine.last_info['stats']['stop']
                else:engine.set_position(fen)
            sources[arm]={key:getattr(engine,key).copy() for keys in groups for key in keys}
            hashes[arm]={key:hashlib.sha256(arr.tobytes()).hexdigest() for key,arr in sources[arm].items()}
            meta[arm]=(list(engine.game_hashes),int(engine.sinfo[zs.SI_GEN]))
        assert meta[0]==meta[4] and meta[0][1]==3
        for a,b,z,now in itertools.product([0,4],repeat=4):
            engine.game_hashes=list(meta[0][0]);engine.last_move=0;engine.sinfo[:]=0;engine.sinfo[zs.SI_GEN]=meta[0][1]
            for keys,arm in zip(groups,[a,b,z],strict=True):
                for key in keys:getattr(engine,key)[:]=sources[arm][key]
            m,s,h=engine.search(c['fen'],60000,60000,max_depth=d+1,allow_rescue=False,watch=(0,0,now,0))
            assert h==d+1 and not engine.last_info['stats']['stop']
            its=[{k:v[k] for k in ('move','score_cp','nodes','depth')} for v in engine.last_info['iterations']]
            rows.append(dict(bits=[a,b,z,now],iterations=its))
        write(f'raw/mix-{i}.json',dict(plan=sha(ROOT/'mix-plan.json'),index=i,hashes=hashes,rows=rows))
        sources.clear()
def verify():
    p=read('mix-plan.json')
    assert p['script']==sha(Path(__file__)) and p['prior']==sha(ROOT/'cross-plan.json')
    for t in p['tasks']:
        i=t['index'];d=t['depth']
        assert sha(ROOT/f'raw/cross-{i}.json')==p['inputs'][str(i)]
        prior=read(f'raw/cross-{i}.json')['rows']
        v=read(f'raw/mix-{i}.json')
        assert v['index']==i and v['plan']==sha(ROOT/'mix-plan.json')
        table={tuple(r['bits']):r['iterations'] for r in v['rows']}
        assert len(table)==len(v['rows'])==16
        for r in prior:
            if not r['forced']:assert table[tuple([r['early']]*3+[r['now']])]==r['iterations']
        for j in [-2,-1]:
            y={k:u[j]['move'] for k,u in table.items()}
            assert all(u[j]['depth']==d+(j==-1) for u in table.values())
            flips=[sum(y[k]!=y[k[:h]+(4,)+k[h+1:]] for k in y if k[h]==0) for h in range(4)]
            print(i,d+(j==-1),flips,' '.join(y[k] for k in sorted(y)))
if __name__=='__main__':
    if len(sys.argv)>1:
        if sys.argv[1]=='check':verify()
        else:worker(int(sys.argv[1]))
    else:
        freeze()
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))
        verify()

