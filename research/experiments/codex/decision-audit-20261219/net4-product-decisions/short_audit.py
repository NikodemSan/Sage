"""Inspect all short responses with full history. No new engine calls."""
from inventory import read, R, roots, sha, store
from collections import Counter
import json,gzip
def audit():
    games=read(R/'games.json')
    out=[];c=Counter()
    for g in games:
        n=g['round']
        boards=None
        for mode in ['scan','deep']:
            with gzip.open(R/'raw'/mode/f'{n:03}.json.gz') as f:r=json.load(f)
            for row in r['rows']:
                lines=[(u,320000 if mode=='scan' else 3000000,v) for u,v in row.get('values',{}).items()]
                if 'nomination' in row:lines.append((None,160000,row['nomination']))
                for forced,limit,item in lines:
                    if item['max_nodes']>=limit or item['trace'][-1]['mate'] is not None:continue
                    if boards is None:boards={d['ply']:b.copy() for b,d in roots(g)}
                    k=row['ply'];b=boards[k].copy()
                    last=item['trace'][-1];u=last['pv'][0]
                    b.push_uci(u)
                    why='third' if b.is_repetition(3) else 'insufficient' if b.is_insufficient_material() else 'fifty' if b.is_fifty_moves() else 'stalemate' if b.is_stalemate() else 'other'
                    obs=dict(round=n,mode=mode,ply=k,forced=forced,reason=why,nodes=item['max_nodes'],last=last,limit=limit,
                             cp_range=sorted({a['cp'] for a in item['trace']}),played=u==row['played'])
                    out.append(obs)
                    c[(why,forced is None,last['cp'],tuple(last['wdl']),len(last['pv']))]+=1
    print(len(out),len(c),c.most_common(16))
    print([v for v in out if v['last']['cp'] or v['reason']=='other'][:3])
    return out
if __name__=='__main__':
    store(R/'short-audit.json',dict(script=sha(R/'short_audit.py'),collection=sha(R/'collected.json'),rows=audit()))
