from replay import *
def select():
    pool=[]
    for cpu in cpus:
        for g,rows in games(cpu):
            if g['sage_score']!=.5: continue
            for j,r in enumerate(rows):
                a=r['response']
                if not a['nodes']:continue
                pool.append((g,rows,j,r,len(chess.Board(r['request']['fen']).piece_map())))
    targets=json.load(open('targets.json'))
    used=set(c['id'] for c in targets)
    drawn=[]
    for c in targets:
        if not c['stable']:continue
        candidates=[(abs(r['ply']-c['p'])+3*abs(n-c['men'])+4*abs(r['response']['nodes']/c['n']-1),i) for i,(g,rows,j,r,n) in enumerate(pool) if g['pair'] not in used and r['engine']==c['arm'] and r['ply']%2==c['p']%2]
        dist,i=min(candidates)
        g,rows,j,r,n=pool[i];used.add(g['pair'])
        drawn.append(dict(id=g['pair'],p=r['ply'],arm=c['arm'],sign=c['sign'],men=n,match=[c['id'],c['p']],start=g['fen'],moves=[x['response']['move'] for x in rows[:j]],fen=r['request']['fen'],played=r['response']['move'],n=r['response']['nodes'],logged=r['response']))
    json.dump(drawn,open('drawn.json','x'),indent=1)
def job2(cpu):
    e=engine(cpu)
    with open(f'drawn{cpu}.jsonl','x') as f:
        for c in json.load(open('drawn.json'))[cpu//2::6]:
            e.load_nnue('../engines/'+c['arm']+'/weights.npz')
            e.new_game();e.sinfo[:]=0
            b=chess.Board(c['start'])
            for move in c['moves']:
                e.set_position(b.fen())
                b.push_uci(move)
            r=search(e,b.fen(),c['n'])
            print(json.dumps(dict(id=c['id'],p=c['p'],arm=c['arm'],**r)),file=f,flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:job2(int(sys.argv[1]))
    else:
        select()
        with cf.ThreadPoolExecutor(6) as pool:list(pool.map(lambda cpu:subprocess.run([sys.executable,'-B',__file__,str(cpu)],check=True),cpus))
