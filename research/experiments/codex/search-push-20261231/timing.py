"""Paired cost of reuse and deferred quiet scoring at depth 14."""
import json, random, time
from build import HERE, BOOK, activate, base, speed, save, verify
def main():
    save(speed(base()))
    activate(0)
    import agent
    verify(agent)
    e = agent.ENGINE
    rng = random.Random(10251)
    rows = []
    for i, position in enumerate(json.loads(BOOK.read_bytes())['tune'][:144]):
        order = [0,1,3]
        rng.shuffle(order)
        row = {}
        for mask in order:
            e.new_game()
            e.sinfo[:] = 0
            e._storage['switches'][0] = mask
            t = time.perf_counter_ns()
            m,cp,dep = e.search(position['fen'],1000000,1000000,max_depth=14,allow_rescue=False)
            ns = time.perf_counter_ns()-t
            row[mask] = [m,int(cp),int(dep),int(e.sinfo[0]),ns]
        assert row[0][:4] == row[1][:4], (i,row)
        rows.append(row)
    for k in (0,1,3):
        nodes=sum(r[k][3] for r in rows)
        ns=sum(r[k][4] for r in rows)
        print(k,nodes,ns,round(nodes*1e9/ns),flush=True)
    (HERE/'timing.json').write_text(json.dumps(rows)+'\n',newline='\n')
if __name__ == '__main__':
    main()
