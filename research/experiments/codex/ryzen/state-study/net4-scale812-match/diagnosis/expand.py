from deep import *
def expand():
    skip={(c['id'],c['p']) for c in json.load(open('cases.json'))}
    leads={r['id']:r['lead']['100'][0] for r in json.load(open('leads.json')) if r['win']}
    cs=[]
    for cpu in cpus:
        ss=iter(map(json.loads,open(f'scout{cpu}.jsonl')))
        for g,rows in games(cpu):
            s=[next(ss) for _ in rows]
            if g['pair'] not in leads: continue
            for j,(r,x) in enumerate(zip(rows,s)):
                if x['p']>leads[g['pair']]+2 or (x['id'],x['p']) in skip:continue
                if not r['response']['nodes'] or (r['side']=='white')==(g['result']=='1-0'):continue
                cs.append(dict(id=g['pair'],p=x['p'],lost=True,sign=1 if r['side']=='white' else -1,arm=r['engine'],n=r['response']['nodes'],logged=r['response'],men=x['men'],ms=r['elapsed_ms'],clock=r['before_ms'],start=g['fen'],moves=[z['response']['move'] for z in rows[:j]],fen=r['request']['fen'],scout=x['pv'][0],played=r['response']['move']))
    print(len(cs),flush=True)
    json.dump(cs,open('extra.json','x'))
def worker(cpu):
    e=setup(cpu)
    try:
        with open(f'check{cpu}.jsonl','x') as f:
            for c in json.load(open('extra.json'))[cpu//2::6]:
                b=board(c)
                free=probe(e,b,160000)
                u=free[-1]['pv'][0]
                q=dict(id=c['id'],p=c['p'],free=free)
                if u!=c['played']:
                    q['moves']={m:probe(e,b,160000,m) for m in (u,c['played'])}
                    gap,s1=diff(c,q)
                    if gap>=40:q['deep']=score(e,c,800000,s1)
                print(json.dumps(q),file=f,flush=True)
    finally:e.quit()
if __name__=='__main__':
    expand()
    with cf.ThreadPoolExecutor(6) as pool:list(pool.map(worker,cpus))
