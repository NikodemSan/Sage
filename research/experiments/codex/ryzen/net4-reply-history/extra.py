from collect import *
def setup():
    sys.path.insert(0,str(Q))
    import window
    tables=window.games();p=read(Q/'plan.json')
    more={};jobs=[{} for _ in range(6)];load=[0]*6
    for f in sorted((Q/'raw').glob('rescan-*.json')):
        for key,r in read(f)['rows'].items():
            if not r['playable']:continue
            t=p['tasks'][key]
            row=next(s['row'] for s in p['samples'] if key in s['tasks'] and s['group']=='v9')
            arm=row['arm'];g=tables[row['archive']][row['round']]
            moves=[dict(ply=v['ply'],request=v['request'],engine=v['engine'],response={k:v['response'][k] for k in ('depth','nodes','move','score_cp','tablebase') if k in v['response']}) for v in g['moves'][:len(t['prefix'])]]
            grades={d:{z:dict(**r[v][d],move=r[v][d]['pv'][0]) for z,v in [('played','actual'),('best','preferred')]} for d in ('20','22')}
            c=dict(**t,arm=arm,opening=row['opening'],archive=row['archive'],round=row['round'],logged=g['moves'][len(t['prefix'])],grades=grades,gap=r['gap'])
            n='g'+str(len(more)+19)
            more[n]=dict(case=c,game=dict(fen=g['fen'],moves=moves))
            i=min(range(6),key=lambda j:load[j])
            jobs[i].setdefault(arm,[]).append(n)
            load[i]+=sum(x['response']['nodes'] or 0 for x in moves if x['engine']==arm)
            print(n,c['opening'],c['played'],i,load[i])
    assert len(more)==9
    write(W/'extra-cases.json',more)
    write(W/'extra.json',dict(jobs=jobs,script=sha(Path(__file__)),source=sha(W/'collect.py'),plan=sha(W/'plan.json'),data=sha(W/'extra-cases.json'),design='All nine distinct playable secondary rescan errors including the other prior ordering success. First v9 game in original plan when duplicated. Separate exploratory extension.'))
if __name__=='__main__':
    if len(sys.argv)==1:
        setup();dispatch(read(W/'extra.json')['jobs'],__file__)
    else:
        import collect
        orig=collect.read
        def redirect(path):
            return orig(W/'extra-cases.json') if path==W/'cases.json' else orig(path)
        collect.read=redirect
        worker(int(sys.argv[1]),sys.argv[2],sys.argv[3:])

