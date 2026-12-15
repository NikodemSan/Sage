from verify import *
def plan(include_warm):
    tasks=[]
    main=[c for c in json.load(open('targets.json')) if c['stable']]
    draw=json.load(open('drawn.json'))
    known=results('final')
    if include_warm:
        rows=read('warm')
        assert sum(bool(r['triple']) for r in rows)==len(main)
        for r in read('more'):known.setdefault((r['id'],r['p']),{'moves':{}})['moves'].update(r['moves'])
    else:
        assert len(read('cold'))==72 and len(read('drawn'))==10
    for c in main+draw:
        key=c['id'],c['p']
        same=lambda r: (r['id'],r['p'])==key
        if include_warm:us={r['triple']['u'] for r in rows if r['triple'] and same(r)} | {r['u'] for r in read('split') if same(r)}
        else:
            us={r['u'] for r in read('cold' if c in main else 'drawn') if same(r)}
            if c in draw:
                if us=={c['played']}:continue
                us.add(c['played'])
        for u in sorted(us-set(known.get(key,{}).get('moves',{}))):
            tasks.append((c,u))
    return tasks
def worker(cpu,tasks,tag):
    rows=tasks[cpu//2::6]
    with open(f'{tag}{cpu}.jsonl','x') as f:
        if not rows:return
        e=setup(cpu)
        try:
            for c,u in rows:
                line=probe(e,board(c),3200000,u)
                print(json.dumps(dict(id=c['id'],p=c['p'],moves={u:line})),file=f,flush=True)
        finally:e.quit()
if __name__=='__main__':
    import sys
    warm=len(sys.argv)>1
    tasks=plan(warm)
    print([(c['id'],c['p'],u) for c,u in tasks],flush=True)
    with cf.ThreadPoolExecutor(6) as pool:list(pool.map(lambda cpu:worker(cpu,tasks,'last' if warm else 'more'),cpus))


