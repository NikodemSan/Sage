from replay import *
def ablate(cpu):
    e=engine(cpu)
    import zsearch as zs
    cases=sorted([c for c in json.load(open('targets.json')) if c['stable'] and c['p']<=54],key=lambda c:-c['p'])
    gameset={g['pair']:rows for core in cpus for g,rows in games(core)}
    with open(f'split{cpu}.jsonl','x') as f:
        for c in cases[[6,8,10,4,2,0].index(cpu)::6]:
            e.new_game();e.sinfo[:]=0;e.sinfo[zs.SI_GEN]=3
            e.load_nnue('../engines/'+c['arm']+'/weights.npz')
            for row in gameset[c['id']]:
                if row['engine']!=c['arm']:continue
                p=row['ply'];a=row['response'];fen=row['request']['fen'];n=a['nodes']
                assert n and n%256!=0
                if p==c['p']:break
                r=search(e,fen,n+1,a['depth'])
                assert (r['u'],r['s'],r['d'],r['n'])==(a['move'],a['score_cp'],a['depth'],n)
                e.push_own_move(e.last_move)
            assert p==c['p']
            learned=['history','cont','caphist','counter','corr']
            state={k:getattr(e,k).copy() for k in ['sinfo','tt','hs']+learned}
            hist=e.game_hashes.copy()
            for tag,reset in [('original',[]),('noTT',['tt']),('noHistory',learned),('neither',['tt']+learned)]:
                for k,v in state.items():getattr(e,k)[:]=0 if k in reset else v
                e.game_hashes=hist.copy()
                r=search(e,fen,n+1,a['depth'] if tag=='original' else 64)
                if tag=='original':assert (r['u'],r['s'],r['d'],r['n'])==(a['move'],a['score_cp'],a['depth'],n)
                print(json.dumps(dict(id=c['id'],p=p,arm=c['arm'],tag=tag,**r)),file=f,flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:ablate(int(sys.argv[1]))
    else:
        with cf.ThreadPoolExecutor(6) as pool:list(pool.map(lambda cpu:subprocess.run([sys.executable,'-B',__file__,str(cpu)],check=True),cpus))
