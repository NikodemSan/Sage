from scout import *
def clip(cp):return max(-300,min(300,cp))
def first(s,sign,t):
    return next((j for j in range(len(s)-5) if min(x['cp']*sign for x in s[j:j+6])>=t),None)
def choose():
    cases=[];leads=[]
    for cpu in cpus:
        ss=iter(map(json.loads,open(f'scout{cpu}.jsonl')))
        for g,rows in games(cpu):
            s=[next(ss) for _ in rows]
            assert all((x['id'],x['p'])==(g['pair'],r['ply']) for r,x in zip(rows,s))
            for sign in (1,-1):
                win=g['result']==('1-0' if sign==1 else '0-1')
                if not win and g['sage_score']!=.5: continue
                idx=first(s,sign,100)
                leads.append(dict(id=g['pair'],leader=g['white' if sign==1 else 'black'],win=win,
                    lead={str(t):None if (j:=first(s,sign,t)) is None else [s[j]['p'],s[j]['men']] for t in (70,100,150)}))
                if win: mover=-sign
                else: mover=sign
                cand=[]
                for j,(r,x,y) in enumerate(zip(rows,s,s[1:])):
                    if win and idx is not None and j>idx+2:break
                    if (1 if r['side']=='white' else -1)!=mover or x['cp']*mover< -100: continue
                    if r['response']['move']==x['pv'][0] or not r['response']['nodes']: continue
                    drop=mover*(clip(x['cp'])-clip(y['cp']))
                    cand.append((drop,-j))
                if not cand: continue
                drop,neg=max(cand);j=-neg;r=rows[j];x=s[j]
                cases.append(dict(id=g['pair'],p=x['p'],lost=win,sign=mover,arm=r['engine'],n=r['response']['nodes'],logged=r['response'],men=x['men'],ms=r['elapsed_ms'],clock=r['before_ms'],start=g['fen'],moves=[z['response']['move'] for z in rows[:j]],fen=r['request']['fen'],drop=drop,scout=x['pv'][0],played=r['response']['move'],cp=x['cp']*mover,after=s[j+1]['cp']*mover))
        assert next(ss,None) is None
    for name,data in [('leads',leads),('cases',cases)]:
        with open(name+'.json','x') as f:json.dump(sorted(data,key=lambda c:(c['id'],c.get('p',0))),f,indent=1)
    print(len(cases),len(leads),flush=True)
def board(c):
    b=chess.Board(c['start'])
    for u in c['moves']:b.push_uci(u)
    assert b.fen()==chess.Board(c['fen']).fen()
    return b
def score(e,c,n,extra=()):
    b=board(c)
    best=probe(e,b,n)
    opts={}
    for u in sorted({c['played'],c['scout'],best[-1]['pv'][0],*extra}):
        line=probe(e,b,n,u)
        assert line[-1]['pv'][0]==u
        opts[u]=line
    return dict(id=c['id'],p=c['p'],free=best,moves=opts)
def grade(cpu):
    e=setup(cpu)
    try:
        with open(f'grade{cpu}.jsonl','x') as f:
            for c in json.load(open('cases.json'))[cpu//2::6]:
                print(json.dumps(score(e,c,160000)),file=f,flush=True)
    finally:e.quit()
if __name__=='__main__':
    choose()
    with cf.ThreadPoolExecutor(6) as pool:list(pool.map(grade,cpus))
