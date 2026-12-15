from replay import *
def warm(cpu):
    e=engine(cpu)
    import zsearch as zs
    cases=[c for c in json.load(open('targets.json')) if c['stable']]
    keys=sorted({(c['id'],c['arm']) for c in cases},key=lambda k:-max(c['p'] for c in cases if c['id']==k[0] and c['arm']==k[1]))
    gameset={g['pair']:rows for core in cpus for g,rows in games(core)}
    with open(f'warm{cpu}.jsonl','x') as f:
        for rid,arm in keys[cpu//2::6]:
            e.new_game();e.sinfo[:]=0;e.sinfo[zs.SI_GEN]=3
            e.load_nnue(f'../engines/{arm}/weights.npz')
            todo={c['p']:c for c in cases if c['id']==rid and c['arm']==arm}
            for row in gameset[rid]:
                if row['ply']>max(todo):break
                if row['engine']!=arm:continue
                p=row['ply'];a=row['response'];fen=row['request']['fen'];n=a['nodes']
                assert not a['tablebase'] and not a['fallback']
                extra={}
                if p in todo:
                    state={k:getattr(e,k).copy() for k in ['sinfo','tt','history','cont','caphist','counter','corr','hs']}
                    hist=e.game_hashes.copy()
                    extra=search(e,fen,n*3)
                    for k,v in state.items():getattr(e,k)[:]=v
                    e.game_hashes=hist
                    del state
                hard=n and n%256==0
                r=search(e,fen,n if hard else n+1,64 if hard else max(1,a['depth']))
                ok=(r['u'],r['n'])==(a['move'],n) and (not n or (r['s'],r['d'])==(a['score_cp'],a['depth']))
                print(json.dumps(dict(id=rid,p=p,arm=arm,logged=a,exact=ok,base=r,triple=extra)),file=f,flush=True)
                if r['u']==a['move']:e.push_own_move(e.last_move)
                else:
                    import zboard as zb
                    buf=e.mvbuf[0];count=zb.gen_moves(e.bd,e.st,buf,False)
                    e.push_own_move(next(int(m) for m in buf[:count] if zb.move_to_uci(m)==a['move']))
if __name__=='__main__':
    if len(sys.argv)>1:warm(int(sys.argv[1]))
    else:
        with cf.ThreadPoolExecutor(6) as pool:list(pool.map(lambda cpu:subprocess.run([sys.executable,'-B',__file__,str(cpu)],check=True),cpus))
