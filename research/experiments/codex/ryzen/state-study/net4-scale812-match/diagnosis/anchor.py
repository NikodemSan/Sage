from verify import *
def run(cpu):
    starts=json.load(open('leads.json'))
    subset=[r for r in starts if r['lead']['100']]
    pool={g['pair']:(g,rows) for lane in cpus for g,rows in games(lane)}
    e=setup(cpu)
    try:
        with open(f'anchor{cpu}.jsonl','x') as f:
            for r in subset[cpus.index(cpu)::len(cpus)]:
                g,rows=pool[r['id']]
                b=chess.Board(g['fen'])
                p=r['lead']['100'][0];sign=1 if r['leader']==g['white'] else -1
                for row in rows:
                    if row['ply']>=p+6:break
                    if row['ply']>=p:
                        q=probe(e,b,160000)
                        print(json.dumps(dict(id=r['id'],p=row['ply'],n=len(b.piece_map()),win=r['win'],sign=sign,cp=sign*q[-1]['cp'],trace=q)),file=f,flush=True)
                    b.push_uci(row['response']['move'])
    finally:e.quit()
if __name__=='__main__':
    with cf.ThreadPoolExecutor(6) as pool:list(pool.map(run,cpus))
