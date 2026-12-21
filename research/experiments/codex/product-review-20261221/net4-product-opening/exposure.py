"""Second stage, sample the existing game paths only after threshold is frozen."""
from scan import *
from collections import Counter,defaultdict
import chess
import numpy as np
target=D/'net4-product-decisions/decisions.json'
def key(fen):
    b=chess.Board(fen)
    return ' '.join(b.fen(en_passant='legal').split()[:4])
def get():
    assert sha(target)=='1916f0ba6bca356c9c375dcc4fa7c01bd6198c9781c6f6ea423eaacb90108c9e'
    z=read(target)
    direct=defaultdict(list)
    for i,r in enumerate(z):
        d=r['decision'];b=chess.Board(d['fen'])
        assert d['ply']==b.ply()
        if b.fullmove_number<=20:
            assert 16<=b.ply()<40
            direct[key(d['fen'])].append(i)
    assert len(direct)==4266 and sum(map(len,direct.values()))==4291
    assert len({z[i]['round'] for v in direct.values() for i in v})==360
    return z,direct
def runframe(args):
    lane,three,required=args
    pin(lane)
    matches=[]
    for i in range(lane,len(sources),6):
        for j,raw in enumerate(unpack(i),1):
            assert raw.startswith(b'{"fen":"')
            fend=raw.index(b'"',8)
            fen=raw[8:fend]
            if fen[:fen.rindex(b' ')] not in three:continue
            rec=json.loads(raw)
            assert rec['fen'].encode('ascii')==fen
            f=key(rec['fen'])
            if f not in required:continue
            b=chess.Board(f)
            a=pick(rec) if b.occupied.bit_count()>=26 else None
            move=None
            if a:
                try:
                    m=b.parse_uci(a[2])
                    if m in b.legal_moves:move=m.uci()
                except ValueError:pass
            matches.append(dict(i=i,j=j,key=f,analysis=a,move=move,sha=digest(raw)))
    return matches
def main():
    begin=time.perf_counter()
    path=R/'threshold.json'
    assert sha(path)==THRESHOLD
    thresh=read(path)
    for name,h in thresh['meta']['sources'].items():assert sha(D/name)==h
    for f in thresh['frames']:assert sha(R/f['path'])==f['sha']
    border=tuple(thresh['meta']['strictly_above'])
    z,direct=get()
    three={k.rsplit(' ',1)[0].encode('ascii') for k in direct}
    with ProcessPoolExecutor(max_workers=6) as pool:
        matches=sorted([r for group in pool.map(runframe,[(i,three,set(direct)) for i in range(6)]) for r in group],
             key=lambda v:(v['i'],v['j']))
    save(R/'matches.json',matches)
    denom=thresh['meta']['rows']
    scale=418700000/denom
    def stats(rows):
        chosen={}
        for r in rows:
            if r['key'] not in chosen or (r['analysis'] or [0,0])[:2]>(chosen[r['key']]['analysis'] or [0,0])[:2]:
                chosen[r['key']]=r
        ids=[];layout=np.zeros((256,2));flags=[];same=0
        for f,r in chosen.items():
            for j in direct[f]:
                d=z[j]['decision'];ids.append(j)
                layout[r['i']]+=[1,d['elapsed_ms']/1000]
                if r['move']==d['move']:same+=1
                if z[j]['primary']:flags.append(j)
        w=np.array([size/256/v['archive']['bytes'] for v in sources])
        counts=layout.sum(0)
        rng=np.random.default_rng(21122602)
        samples=rng.integers(256,size=(20000,256))
        spread=np.quantile(layout[samples].sum(1)*scale/360,[.025,.975],axis=0)
        return dict(archive_matches=len(rows),unique=len(chosen),duplicate_rows=len(rows)-len(chosen),decisions=sorted(ids),
           matched=len(ids),games=len({z[i]['round'] for i in ids}),openings=len({z[i]['opening'] for i in ids}),
           starts=sum(z[i]['decision']['ply']==16 for i in ids),same=same,flagged=sorted(flags),match_seconds=counts[1],
           contributing_frames=int((layout[:,0]>0).sum()),max_frame=int(max(layout[:,0])),
           per_game=(counts/360).tolist(),projected=(counts*scale/360).tolist(),frame_spread=spread.tolist(),
           compressed_projection=(w@layout/360).tolist())
    anyhits=stats(matches)
    eligible=stats([r for r in matches if r['move']])
    selected=stats([r for r in matches if r['move'] and tuple(r['analysis'][:2])>border])
    enough=bool((selected['projected'][0]>=1.5 and selected['projected'][1]>=4) or len(selected['flagged'])>=2)
    d=dict(inputs={v.relative_to(D).as_posix():sha(v) for v in [path,target,Path(__file__),R/'matches.json']},
          fields=['decisions','seconds'],scale=scale,total=len(z),eligible=4291,
          invalid=sum(bool(r['analysis']) and not r['move'] for r in matches),any=anyhits,
          quality=eligible,capacity=selected,meets=bool(enough),seconds=time.perf_counter()-begin,
          env=dict(python=sys.version,numpy=np.__version__,chess=chess.__version__))
    save(R/'result.json',d)
    for v in [anyhits,eligible,selected]:print({k:w for k,w in v.items() if k!='decisions'})
    print('enough',enough,'cpu wall',d['seconds'],sha(R/'result.json'))
THRESHOLD='c6268bdb23f5c803fbf29140c83cef8b6bfb3bc3798dfa93a1252f8c9af04594'
if __name__=='__main__':main()
