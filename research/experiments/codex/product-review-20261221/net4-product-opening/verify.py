"""Independent game and sample recount with standard library decompression."""
import sys,hashlib,json,ctypes,time
from concurrent.futures import ProcessPoolExecutor
from compression import zstd
from pathlib import Path
from collections import defaultdict
import chess
R=Path(__file__).resolve().parent;D=R.parent
P=D/'net4-sibling-source/pilot'
read=lambda f:json.loads(f.read_bytes())
dig=lambda x:hashlib.sha256(x).hexdigest()
sha=lambda f:dig(f.read_bytes())
def cpu(lane,triples):
    w=ctypes.windll.kernel32
    assert w.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(lane*2)))
    assert w.SetPriorityClass(ctypes.c_void_p(-1),0x4000)
    sources=read(P/'sources.json')
    threshold=read(R/'threshold.json')
    found=[];n=entered=crowded=0
    for i in range(lane,256,6):
        data=(P/f'frames/{i:03d}.zst').read_bytes()
        assert dig(data)==sources[i]['archive']['sha256']
        u=zstd.decompress(data[12:])
        assert dig(u)==sources[i]['plain']
        pairs=[]
        for j,line in enumerate(u.split(b'\n')[1:-1],1):
            n+=1
            a=line.split(b'"',4)[3]
            trace=a.rsplit(b' ',1)[0] in triples
            full=len(a.split(b' ',1)[0].translate(None,b'/12345678'))>=26
            if not full and not trace:continue
            r=json.loads(line)
            assert a==r['fen'].encode()
            if full:crowded+=1
            ok=[e for e in r['evals'] if full and e['depth']>=25 and e['knodes']>=3000 and e['pvs']
                and e['pvs'][0].get('line','') and -120<=e['pvs'][0].get('cp',300)<=120]
            item=None;mv=None
            if ok:
                v=max(ok,key=lambda v:(v['knodes'],v['depth']))
                item=[v['knodes'],v['depth'],v['pvs'][0]['line'].split()[0],v['pvs'][0]['cp']]
                pairs.append(item[:2])
            if trace:
                b=chess.Board(r['fen'])
                k=b.epd(en_passant='legal')
                if item:mv=b.parse_uci(item[2]).uci()
                found.append(dict(i=i,j=j,key=k,analysis=item,move=mv,sha=dig(line)))
        f=threshold['frames'][i]
        assert sha(R/f['path'])==f['sha'] and sorted(pairs,reverse=True)==read(R/f['path'])
        entered+=len(pairs)
    return n,crowded,entered,found
def main():
    start=time.perf_counter()
    t=read(R/'threshold.json');res=read(R/'result.json')
    assert sha(R/'result.json')=='7195b5bf72beee40b53e84a9df4e81e2b064b6fa69d2d173cee5544c7ef7c898'
    for k,v in {**t['meta']['sources'],**res['inputs']}.items():assert sha(D/k)==v
    z=read(D/'net4-product-decisions/decisions.json')
    exp=defaultdict(list)
    for i,r in enumerate(z):
        b=chess.Board(r['decision']['fen'])
        if b.ply()<40:exp[b.epd(en_passant='legal')].append(i)
    triples={' '.join(k.split()[:3]).encode() for k in exp}
    with ProcessPoolExecutor(max_workers=6) as pool:
        futures=[pool.submit(cpu,k,triples) for k in range(6)]
        out=[f.result() for f in futures]
    meta=t['meta']
    for j,k in enumerate(['rows','crowded','eligible']):assert sum(r[j] for r in out)==meta[k]
    matched=[v for r in out for v in r[3] if v['key'] in exp]
    assert sorted(matched,key=lambda y:(y['i'],y['j']))==read(R/'matches.json')
    assert len(matched)==len({v['key'] for v in matched})
    border=meta['strictly_above'];more=tie=0
    for r in t['frames']:
        for pair in read(R/r['path']):
            more+=pair>border;tie+=pair==border
    assert more==meta['kept'] and more<=1750000*31215132//418700000<more+tie
    for k in ('any','quality','capacity'):
        rows=[r for r in matched if k=='any' or r['move'] and (k=='quality' or r['analysis'][:2]>border)]
        ids=sorted(i for r in rows for i in exp[r['key']])
        obs=res[k]
        assert ids==obs['decisions'] and obs['matched']==len(ids) and [i for i in ids if z[i]['primary']]==obs['flagged']
        assert len(set(z[i]['round'] for i in ids))==obs['games'] and len(set(z[i]['opening'] for i in ids))==obs['openings']
        assert sum(z[i]['decision']['move']==r['move'] for r in rows for i in exp[r['key']])==obs['same']
        tot=sum(z[i]['decision']['elapsed_ms'] for i in ids)*.001
        assert abs(tot-obs['match_seconds'])<1e-6
        assert all(abs(x*418700000/31215132/360-y)<1e-9 for x,y in zip([len(ids),tot],obs['projected']))
    x=res['capacity']
    assert not res['meets'] and len(x['flagged'])<2 and x['projected'][0]<1.5 and x['projected'][1]<4
    d=dict(score=sha(R/'result.json'),code=sha(R/'verify.py'),intersections=len(matched),records=meta['rows'],
        python=sys.version,chess=chess.__version__,wall=time.perf_counter()-start)
    (R/'verified.json').open('x').write(json.dumps(d,indent=2)+'\n')
    print(d)
if __name__=='__main__':main()
