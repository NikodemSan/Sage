from deep import *
def read(prefix):
    return [q for cpu in cpus for q in map(json.loads,open(f'{prefix}{cpu}.jsonl'))]
def overview():
    cold=read('cold')
    warm=read('warm')
    print('Cold',len(cold),'warm',len(warm),'mismatches',[(r['id'],r['p']) for r in warm if not r['exact']])
    for c in json.load(open('targets.json')):
        if not c['stable']:continue
        key=lambda r:r['id']==c['id'] and r['p']==c['p']
        x=sorted(filter(key,cold),key=lambda r:(r['arm']!=c['arm'],r['m']))
        w=next((r for r in warm if key(r) and r['arm']==c['arm']),None)
        print(c['id'],c['p'],c['arm'],c['played'],c['logged']['score_cp'],[(r['u'],r['s']) for r in x], w and (w['exact'],w['triple']['u'],w['triple']['s']),c['s2'])
def audit(cpu):
    e=setup(cpu)
    try:
        with open(f'final{cpu}.jsonl','x') as f:
            for c in [c for c in json.load(open('targets.json')) if c['stable']][cpu//2::6]:
                b=board(c)
                candidates={u for u,s in c['s1'].items() if s-c['s1'][c['played']]>=70 and c['s2'][u]-c['s2'][c['played']]>=70}
                opts={u:probe(e,b,3200000,u) for u in sorted(candidates|{c['played']})}
                print(json.dumps(dict(id=c['id'],p=c['p'],moves=opts)),file=f,flush=True)
    finally:e.quit()
if __name__=='__main__':
    import sys
    if len(sys.argv)==1:overview()
    else:
        with cf.ThreadPoolExecutor(6) as pool:list(pool.map(audit,cpus))
