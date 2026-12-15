from cases import *
def results(prefix):
    return {(q['id'],q['p']):q for cpu in cpus for q in map(json.loads,open(f'{prefix}{cpu}.jsonl'))}
def diff(c,q):
    s={m:line[-1]['cp']*c['sign'] for m,line in q['moves'].items()}
    return max(s.values())-s[c['played']],s
def shortlist():
    q=results('grade')
    cs=json.load(open('cases.json'))
    assert len(q)==len(cs)
    for c in cs:
        c['gap'],c['s1']=diff(c,q[c['id'],c['p']])
    chosen=[c for c in cs if c['lost'] or c['gap']>=40]
    print(len(chosen),len(cs),flush=True)
    json.dump(chosen,open('short.json','x'),indent=1)
def deep(cpu):
    e=setup(cpu)
    try:
        with open(f'deep{cpu}.jsonl','x') as f:
            for c in json.load(open('short.json'))[cpu//2::6]:
                print(json.dumps(score(e,c,800000,c['s1'])),file=f,flush=True)
    finally:e.quit()
if __name__=='__main__':
    shortlist()
    with cf.ThreadPoolExecutor(6) as pool:list(pool.map(deep,cpus))
